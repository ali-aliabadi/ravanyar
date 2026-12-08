import { privateRating } from "./private-rating.js";

export async function renderSessionFeedback(view, bookingId) {
  return privateRating(view, {
    path: `/me/bookings/${encodeURIComponent(bookingId)}/feedback`,
    title: "ارزیابی جلسه", backHref: "#bookings", backText: "بازگشت به نوبت‌ها",
    question: "تجربهٔ شما از جلسه", removeText: "امتیاز این جلسه حذف می‌شود.",
    criteria: { punctuality: "وقت‌شناسی", booking_ease: "سهولت رزرو", communication: "ارتباط حرفه‌ای" },
  });
}
