import assert from "node:assert/strict";
import test from "node:test";
import { visibleRoute } from "../frontend/mvp.js";

test("MVP navigation keeps care, onboarding, safety and their admin tools", () => {
  for (const hash of [
    "#find/id/move/booking", "#bookings/call/id", "#bookings/checkout/id", "#record/timeline",
    "#record/sharing", "#record/note/id", "#exercises/item/id", "#planner/week", "#journal",
    "#explore/assigned", "#explore/questions", "#guide/devices", "#guide/trusted-contact", "#account",
    "#profile", "#slots/prepare/id", "#notes/consent/id", "#journal-shares", "#review",
    "#payment-reviews/appointments/id", "#technical-reviews", "#appointment-metrics", "#resource-reviews",
  ]) assert.equal(visibleRoute(hash), true, hash);
});

test("later features stay hidden even through nested bookmarks", () => {
  for (const hash of [
    "#referrals/create/id", "#marketplace", "#workshops/live/id", "#assessment-instruments",
    "#workplace", "#guide/cases", "#guide/child-centres", "#guide/play", "#guide/workplace",
    "#guide/mentoring-requests/call/id", "#explore/arts/film", "#record/assessments/id",
    "#bookings/feedback/id", "#bookings/feedback-share/id", "#notes/assessment/id",
    "#notes/shared-feedback", "#notes/feedback/id", "#payment-reviews/packs/id",
    "#payment-reviews/marketplace", "#payment-reviews/workshops/id", "#planner/new/study",
  ]) assert.equal(visibleRoute(hash), false, hash);
});
