"""Removing a customer's personal details on request, without losing the business's records."""

from __future__ import annotations

from beanie.operators import In

from app.core.deps import trigger_revalidation
from app.core.errors import ConflictError
from app.core.time import utcnow
from app.modules.audit.service import log_action
from app.modules.bookings.models import Booking, BookingStatus
from app.modules.content.models import Review
from app.modules.customers.models import Customer, PasswordReset
from app.modules.users.models import Session, User

DELETED_NAME = "Deleted customer"


async def delete_customer(customer: Customer, actor: User) -> None:
    """Bookings stay, without anything that says whose they were, so income reports still add up.

    The account goes last: if something fails halfway, the same request can simply be sent again.
    """
    customer_id = str(customer.id)
    mine = Booking.customer_id == customer_id
    open_trip = await Booking.find_one(
        mine, In(Booking.status, [BookingStatus.PENDING_APPROVAL, BookingStatus.CONFIRMED])
    )
    if open_trip:  # staff still need to be able to call this person
        raise ConflictError(f"Finish or cancel booking {open_trip.reference} first")

    booking_ids = [str(b.id) for b in await Booking.find(mine).to_list()]
    reviews = await Review.find(In(Review.booking_id, booking_ids)).delete()
    await Booking.get_pymongo_collection().update_many(
        {"customer_id": customer_id},
        {
            "$set": {
                "customer_id": "",
                "contact": {"name": DELETED_NAME, "email": "", "phone": ""},
                # Free text, where staff or the guest may have written anything.
                "notes": "",
                "status_reason": "",
                "payment_notes": "",
                "review_id": None,
                "updated_at": utcnow(),
            }
        },
    )
    await Session.find(Session.kind == "customer", Session.user_id == customer_id).delete()
    await PasswordReset.find(PasswordReset.customer_id == customer_id).delete()
    await customer.delete()
    await log_action(
        "DELETE_CUSTOMER", "customer", customer_id, str(actor.id), "admin", metadata={"bookings_kept": len(booking_ids)}
    )
    if reviews and reviews.deleted_count:
        trigger_revalidation()
