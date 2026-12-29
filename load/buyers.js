import http from "k6/http";
import { check } from "k6";

const event = JSON.parse(open("./event.json"));
const BUYERS = Number(__ENV.BUYERS || 10);
const API = "http://127.0.0.1:8000";

export const options = {
  scenarios: {
    rush: { executor: "per-vu-iterations", vus: BUYERS, iterations: 1 },
  },
  summaryTrendStats: ["med", "p(95)", "max"],
  thresholds: {
    checks: ["rate==1"],
    "http_req_duration{step:hold}": ["p(95)<5000"],
    "http_req_duration{step:checkout}": ["p(95)<5000"],
  }
};

// "taken" is a normal answer, not an error
http.setResponseCallback(http.expectedStatuses(200, 201, 409));

export default function () {
  const seat = event.seat_ids[Math.floor(Math.random() * event.seat_ids.length)];

  const hold = http.post(
    `${API}/events/${event.event_id}/holds`,
    JSON.stringify({ seat_ids: [seat] }),
    { headers: { "Content-Type": "application/json" }, tags: { step: "hold" } }
  );
  check(hold, { "hold: got it or taken": (res) => res.status === 201 || res.status === 409 });

  if (hold.status !== 201) return; // didn't get the seat, so give up

  const orderId = hold.json("order_id");
  const checkout = http.post(
    `${API}/orders/${orderId}/checkout`,
    JSON.stringify({ card_token: "tok_test" }),
    {
      headers: {
        "Content-Type": "application/json",
        "Idempotency-Key": `buyer-${__VU}-${Date.now()}`,
      }, tags: { step: "checkout" },
    }
  );
  const okay = __ENV.OUTAGE ? [200, 409] : [200];
  check(checkout, { "checkout: paid": (res) => okay.includes(res.status)});
}