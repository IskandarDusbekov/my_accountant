"""Qarz daftari view'lari — kontakt + operatsiyalar, ulash va uzish."""
from collections import defaultdict
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import approved_required
from notifications import services as notify

from .forms import DebtContactForm, DebtEntryForm
from .models import CURRENCY_SYMBOL, DebtContact, DebtEntry

User = get_user_model()

LS = DebtContact.LinkStatus
CS = DebtContact.Status
CUR_ORDER = ['UZS', 'USD']


def _cur_list(d):
    """{cur: amount} -> tartibli [{code, symbol, amount}] (0 dan farqlilar)."""
    codes = [c for c in CUR_ORDER if c in d] + [c for c in d if c not in CUR_ORDER]
    return [
        {'code': c, 'symbol': CURRENCY_SYMBOL.get(c, c), 'amount': d[c]}
        for c in codes if d[c]
    ]


# ---------------------------------------------------------------------------
# Yordamchilar
# ---------------------------------------------------------------------------
def _accessible(user, uuid):
    """Egasi yoki qabul qilingan qarshi tomon kira oladigan kontakt."""
    return (
        DebtContact.objects.filter(
            Q(user=user) | Q(linked_user=user, link_status=LS.ACCEPTED)
        )
        .filter(uuid=uuid)
        .prefetch_related('entries')
        .first()
    )


def _other_party(contact, actor):
    """Kontakt bo'yicha ikkinchi tomon (agar ulangan bo'lsa)."""
    if contact.link_status != LS.ACCEPTED or not contact.linked_user_id:
        return None
    if actor.id == contact.user_id:
        return contact.linked_user
    if actor.id == contact.linked_user_id:
        return contact.user
    return None


# ---------------------------------------------------------------------------
# Ro'yxat
# ---------------------------------------------------------------------------
@approved_required
def debt_list(request):
    flt = request.GET.get('filter', '')

    owned_qs = DebtContact.objects.filter(user=request.user).prefetch_related('entries')
    owned = []
    receivable = defaultdict(lambda: Decimal('0'))
    payable = defaultdict(lambda: Decimal('0'))
    for c in owned_qs:
        nets = c.nets()  # {currency: net}
        for cur, net in nets.items():
            if net > 0:
                receivable[cur] += net
            elif net < 0:
                payable[cur] += -net
        maxabs = max((abs(v) for v in nets.values()), default=Decimal('0'))
        owned.append({'c': c, 'nets': _nets_list(nets), 'maxabs': maxabs})

    if flt == 'receivable':
        owned = [i for i in owned if any(n['amount'] > 0 for n in i['nets'])]
    elif flt == 'payable':
        owned = [i for i in owned if any(n['amount'] < 0 for n in i['nets'])]
    owned.sort(key=lambda i: i['maxabs'], reverse=True)

    # Menga ulangan (men qarshi tomonman) — sof balans teskari ko'rsatiladi
    shared_qs = (
        DebtContact.objects
        .filter(linked_user=request.user, link_status=LS.ACCEPTED)
        .exclude(user=request.user)
        .select_related('user')
        .prefetch_related('entries')
    )
    shared = [
        {'c': c, 'nets': _nets_list({cur: -v for cur, v in c.nets().items()})}
        for c in shared_qs
    ]

    pending = (
        DebtContact.objects
        .filter(linked_user=request.user, link_status=LS.PENDING)
        .select_related('user', 'link_requested_by')
    )

    return render(request, 'finance/debt_list.html', {
        'owned': owned, 'shared': shared, 'pending': pending,
        'receivable': _cur_list(dict(receivable)),
        'payable': _cur_list(dict(payable)),
        'filter': flt,
    })


def _nets_list(nets):
    """{cur: net} -> tartibli [{code, symbol, amount}]."""
    codes = [c for c in CUR_ORDER if c in nets] + [
        c for c in nets if c not in CUR_ORDER
    ]
    return [
        {'code': c, 'symbol': CURRENCY_SYMBOL.get(c, c), 'amount': nets[c]}
        for c in codes
    ]


# ---------------------------------------------------------------------------
# Kontakt yaratish / o'chirish
# ---------------------------------------------------------------------------
@approved_required
def contact_create(request):
    if request.method == 'POST':
        form = DebtContactForm(request.POST, user=request.user)
        if form.is_valid():
            contact = form.save()
            messages.success(request, "Kontakt qo'shildi.")
            return redirect('finance:debt_detail', uuid=contact.uuid)
    else:
        form = DebtContactForm(user=request.user)
    return render(request, 'finance/simple_form.html', {
        'form': form, 'title': "Yangi kontakt",
    })


@approved_required
def contact_delete(request, uuid):
    contact = get_object_or_404(DebtContact, uuid=uuid, user=request.user)
    if request.method == 'POST':
        contact.delete()
        messages.info(request, "Kontakt o'chirildi.")
        return redirect('finance:debt_list')
    return render(request, 'finance/confirm_delete.html', {'object': contact})


# ---------------------------------------------------------------------------
# Kontakt tafsiloti (tarix + balanslar)
# ---------------------------------------------------------------------------
@approved_required
def contact_detail(request, uuid):
    contact = _accessible(request.user, uuid)
    if contact is None:
        messages.error(request, "Kontakt topilmadi.")
        return redirect('finance:debt_list')

    is_owner = contact.user_id == request.user.id
    entries = list(contact.entries.select_related('added_by').all())

    GAVE = DebtEntry.Direction.GAVE
    RECEIVED = DebtEntry.Direction.RECEIVED

    # Har bir operatsiyani foydalanuvchi nuqtai nazaridan belgilaymiz
    display = []
    for e in entries:
        you_gave = (is_owner and e.direction == GAVE) or (
            not is_owner and e.direction == RECEIVED
        )
        display.append({'e': e, 'you_gave': you_gave})

    # Har valyuta bo'yicha ALOHIDA jami va sof qoldiq (perspektiv bilan)
    ct = contact.currency_totals()
    codes = [c for c in CUR_ORDER if c in ct] + [c for c in ct if c not in CUR_ORDER]
    summary = []
    for cur in codes:
        t = ct[cur]
        if is_owner:
            given, taken, net = t['gave'], t['received'], t['net']
        else:
            given, taken, net = t['received'], t['gave'], -t['net']
        summary.append({
            'code': cur, 'symbol': CURRENCY_SYMBOL.get(cur, cur),
            'given': given, 'taken': taken, 'net': net,
        })

    other = _other_party(contact, request.user)
    is_settle_requester = contact.settle_requested_by_id == request.user.id

    return render(request, 'finance/debt_detail.html', {
        'contact': contact,
        'display_entries': display,
        'summary': summary,
        'is_owner': is_owner,
        'other_party': other,
        'is_settle_requester': is_settle_requester,
    })


# ---------------------------------------------------------------------------
# Operatsiya qo'shish / tahrirlash / o'chirish
# ---------------------------------------------------------------------------
@approved_required
def entry_add(request, uuid):
    contact = _accessible(request.user, uuid)
    if contact is None:
        messages.error(request, "Kontakt topilmadi.")
        return redirect('finance:debt_list')

    is_owner = contact.user_id == request.user.id
    counterparty = not is_owner  # ulangan qarshi tomon faqat "qarz oldim"

    if request.method == 'POST':
        form = DebtEntryForm(
            request.POST, request.FILES, user=request.user, counterparty=counterparty,
        )
        if form.is_valid():
            entry = form.save(commit=False)
            entry.contact = contact
            entry.added_by = request.user
            entry.save()
            # Uzilgan hisob qayta ochiladi
            if contact.status == CS.SETTLED:
                contact.status = CS.ACTIVE
                contact.save(update_fields=['status'])
            notify.notify_debt_entry(contact, entry, actor=request.user)
            messages.success(request, "Operatsiya qo'shildi.")
            return redirect('finance:debt_detail', uuid=uuid)
    else:
        initial = {}
        d = request.GET.get('dir')
        if d in (DebtEntry.Direction.GAVE, DebtEntry.Direction.RECEIVED):
            initial['direction'] = d
        form = DebtEntryForm(
            user=request.user, counterparty=counterparty, initial=initial,
        )

    return render(request, 'finance/debt_entry_form.html', {
        'form': form, 'contact': contact, 'counterparty': counterparty,
        'title': "Operatsiya qo'shish",
    })


@approved_required
def entry_edit(request, pk):
    # Faqat egasi tahrirlaydi
    entry = get_object_or_404(DebtEntry, pk=pk, contact__user=request.user)
    if request.method == 'POST':
        form = DebtEntryForm(request.POST, request.FILES, instance=entry, user=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Operatsiya yangilandi.")
            return redirect('finance:debt_detail', uuid=entry.contact.uuid)
    else:
        form = DebtEntryForm(instance=entry, user=request.user)
    return render(request, 'finance/debt_entry_form.html', {
        'form': form, 'contact': entry.contact, 'counterparty': False,
        'title': "Operatsiyani tahrirlash",
    })


@approved_required
def entry_delete(request, pk):
    entry = get_object_or_404(DebtEntry, pk=pk, contact__user=request.user)
    contact_uuid = entry.contact.uuid
    if request.method == 'POST':
        entry.delete()
        messages.info(request, "Operatsiya o'chirildi.")
        return redirect('finance:debt_detail', uuid=contact_uuid)
    return render(request, 'finance/confirm_delete.html', {'object': entry})


# ---------------------------------------------------------------------------
# Foydalanuvchini ulash (username orqali)
# ---------------------------------------------------------------------------
@approved_required
@require_POST
def link_request(request, uuid):
    from accounts.utils import normalize_phone

    contact = get_object_or_404(DebtContact, uuid=uuid, user=request.user)
    phone = normalize_phone(request.POST.get('phone', ''))
    target = (
        User.objects.filter(phone=phone, phone_verified=True).first()
        if phone else None
    )

    if phone is None:
        messages.error(request, "Telefon raqam noto'g'ri. Masalan: +998901234567")
    elif target is None:
        messages.error(request, "Bu raqam bilan ro'yxatdan o'tgan foydalanuvchi topilmadi.")
    elif target.id == request.user.id:
        messages.error(request, "O'zingizni ulay olmaysiz.")
    else:
        contact.linked_user = target
        contact.link_status = LS.PENDING
        contact.link_requested_by = request.user
        contact.save(update_fields=['linked_user', 'link_status', 'link_requested_by'])
        notify.notify_link_request(contact, target, request.user)
        messages.success(request, f"{target} ga ulanish so'rovi yuborildi.")
    return redirect('finance:debt_detail', uuid=uuid)


@approved_required
@require_POST
def link_respond(request, uuid):
    contact = get_object_or_404(
        DebtContact, uuid=uuid, linked_user=request.user, link_status=LS.PENDING,
    )
    action = request.POST.get('action')
    if action == 'accept':
        contact.link_status = LS.ACCEPTED
        contact.save(update_fields=['link_status'])
        notify.notify_link_accepted(contact, request.user)
        messages.success(request, "Ulanish qabul qilindi.")
        return redirect('finance:debt_detail', uuid=uuid)
    else:
        contact.link_status = LS.REJECTED
        contact.linked_user = None
        contact.save(update_fields=['link_status', 'linked_user'])
        messages.info(request, "So'rov rad etildi.")
    return redirect('finance:debt_list')


@approved_required
@require_POST
def link_disconnect(request, uuid):
    # Egasi ulanishni uzadi
    contact = get_object_or_404(DebtContact, uuid=uuid, user=request.user)
    contact.linked_user = None
    contact.link_status = LS.NONE
    contact.link_requested_by = None
    contact.save(update_fields=['linked_user', 'link_status', 'link_requested_by'])
    messages.info(request, "Ulanish uzildi.")
    return redirect('finance:debt_detail', uuid=uuid)


# ---------------------------------------------------------------------------
# Hisobni uzish (settle)
# ---------------------------------------------------------------------------
@approved_required
@require_POST
def settle_request(request, uuid):
    contact = _accessible(request.user, uuid)
    if contact is None:
        messages.error(request, "Kontakt topilmadi.")
        return redirect('finance:debt_list')

    other = _other_party(contact, request.user)
    if other is None:
        # Ulanmagan — egasi to'g'ridan-to'g'ri uzadi
        contact.status = CS.SETTLED
        contact.save(update_fields=['status'])
        messages.success(request, "Hisob uzildi (yopildi).")
    else:
        contact.status = CS.SETTLE_PENDING
        contact.settle_requested_by = request.user
        contact.save(update_fields=['status', 'settle_requested_by'])
        notify.notify_settle_request(contact, other, request.user)
        messages.info(request, "Uzish so'rovi yuborildi. Qarshi tomon tasdiqlashi kerak.")
    return redirect('finance:debt_detail', uuid=uuid)


@approved_required
@require_POST
def settle_confirm(request, uuid):
    contact = _accessible(request.user, uuid)
    if contact is None or contact.status != CS.SETTLE_PENDING:
        return redirect('finance:debt_list')
    if contact.settle_requested_by_id == request.user.id:
        messages.warning(request, "Siz so'ragansiz — qarshi tomon tasdiqlashi kerak.")
        return redirect('finance:debt_detail', uuid=uuid)
    contact.status = CS.SETTLED
    contact.save(update_fields=['status'])
    notify.notify_settle_confirmed(contact, request.user)
    messages.success(request, "Hisob uzildi (yopildi).")
    return redirect('finance:debt_detail', uuid=uuid)


@approved_required
@require_POST
def settle_cancel(request, uuid):
    contact = _accessible(request.user, uuid)
    if contact is None:
        return redirect('finance:debt_list')
    contact.status = CS.ACTIVE
    contact.settle_requested_by = None
    contact.save(update_fields=['status', 'settle_requested_by'])
    messages.info(request, "Uzish bekor qilindi.")
    return redirect('finance:debt_detail', uuid=uuid)
