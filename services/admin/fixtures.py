"""Synthetic routing cases. Expected destinations are kept outside the email.

Each scenario has four different supporting facts and a version with and without
the supporting file. Generate the numeric logs only when actually sending them.
"""
import json
import math
from dataclasses import dataclass
from email.message import EmailMessage


# Each entry supplies a subject, customer request, supporting field and four
# possible values. These facts also populate the corresponding attachment.
SCENARIOS = {
    "billing": (
        ("Duplicate payment", "My card shows the same purchase twice. Please reverse the extra charge.", "Payment", ("CHF 42.90", "EUR 16.20", "GBP 79.95", "USD 29.40")),
        ("Missing refund", "You confirmed my refund but it hasn't reached my account. Please trace the credit.", "Refund approved", ("3 February", "12 April", "8 June", "22 August")),
        ("Renewal price changed", "My renewal invoice uses a higher rate than my signed quote. Could you correct the amount?", "Quoted annual price", ("CHF 240", "CHF 310", "CHF 460", "CHF 520")),
        ("Billed after cancellation", "I have a cancellation confirmation but the direct debit continued. Please refund the later payments.", "Cancellation confirmed", ("12 January", "4 March", "17 May", "2 July")),
        ("Unapplied account credit", "The amount you credited last month did not reduce the latest bill. Please apply it.", "Promised credit", ("CHF 19", "CHF 35", "CHF 57", "CHF 82")),
        ("Request an invoice correction", "Could you reissue the invoice with the legal entity shown on our purchase agreement?", "Entity on agreement", ("Birch Works", "Alpine Office", "Maple Studio", "Linden Design")),
        ("Paid invoice reminder", "Your payment reminder refers to an invoice we already settled. Could you match the bank transfer?", "Transfer reference", ("ORCHID17", "WILLOW24", "MAPLE38", "ASPEN45")),
        ("Discount missing", "My promotional code was accepted but the invoice still shows full price. Please adjust the total.", "Confirmed discount", ("5%", "10%", "15%", "20%")),
        ("Wrong subscription tier", "I was billed for a more expensive plan than the one on my subscription confirmation.", "Confirmed plan", ("Individual", "Starter", "Seasonal", "Education")),
        ("Unexpected surcharge", "Please explain the extra fee on my invoice and refund it if charged in error.", "Invoice line", ("Handling supplement", "Weekend fee", "Processing charge", "Service supplement")),
    ),
    "orders": (
        ("Parcel still in transit", "My package has missed its delivery date. Can someone check with the carrier?", "Last tracking event", ("At depot", "Departed hub", "Sorted for delivery", "Awaiting dispatch")),
        ("Wrong item delivered", "The product in the parcel doesn't match my order. Please arrange an exchange.", "Item ordered", ("linen shirt", "desk lamp", "wool scarf", "glass jug")),
        ("Delivery address change", "I just placed an order. Please update the destination before the parcel leaves.", "Delivery location", ("North reception", "West entrance", "South loading bay", "East collection desk")),
        ("Incomplete shipment", "Only part of the order arrived. Could you send the missing item?", "Missing item", ("power lead", "assembly kit", "carrying strap", "second shelf")),
        ("Parcel marked delivered", "Tracking says delivered but no parcel arrived. Can the courier check where it went?", "Recorded delivery time", ("09:10", "11:45", "14:20", "17:05")),
        ("Item damaged in transit", "The carton was crushed and the item inside is broken. Can you ship a replacement?", "Damaged item", ("ceramic bowl", "framed print", "glass lid", "mirror")),
        ("Collection code missing", "The parcel is waiting at a pickup point but the collection code never arrived.", "Pickup point", ("Station locker", "Library counter", "Market kiosk", "Town hall locker")),
        ("Return label needed", "I'd like to send back an unused item. Please provide a return shipping label.", "Item to return", ("blue jacket", "desk organiser", "backpack", "travel pillow")),
        ("Reschedule delivery", "I will be away on the proposed delivery date. Can the courier offer another slot?", "Preferred slot", ("Monday morning", "Tuesday evening", "Thursday afternoon", "Friday morning")),
        ("Carrier returning parcel", "The courier is returning my parcel to the sender. Please arrange redelivery.", "Carrier reason", ("Access unavailable", "Address incomplete", "Pickup expired", "Door code missing")),
    ),
    "technical": (
        ("Network latency spikes", "The connection stalls briefly during each test. Could you investigate the latency readings?", "latency_ms", ("video call", "file sync", "voice call", "game session")),
        ("Fan speed jumps", "The controller unexpectedly speeds up the fan. Can you investigate the readings?", "fan_rpm", ("idle cycle", "warm-up cycle", "cool-down cycle", "standby cycle")),
        ("Voltage sensor jumps", "The voltage monitor briefly reports a jump under steady load. Can you check the device?", "voltage_v", ("bench A", "bench B", "field unit C", "test unit D")),
        ("Latency during save", "The editor freezes when saving and elapsed time jumps. Could you investigate?", "save_ms", ("a draft", "a template", "a shared document", "a new project")),
        ("Temperature reading spikes", "Our test logger suddenly reports higher temperatures. Please check the sensor.", "temperature_c", ("cold store", "test enclosure", "packing room", "dry cabinet")),
        ("Unexpected memory growth", "Memory use jumps during a routine operation. Please check the application.", "memory_mb", ("import", "export", "preview", "refresh")),
        ("Repeated pressure spikes", "The pressure gauge jumps during a steady test cycle. Could you investigate?", "pressure_kpa", ("test stand one", "test stand two", "test stand three", "test stand four")),
        ("Response times jump", "The API starts answering slowly during normal use. Could you investigate the timings?", "response_ms", ("search endpoint", "catalog endpoint", "report endpoint", "upload endpoint")),
        ("Display brightness jumps", "The brightness sensor reports a burst despite fixed lighting. Can you check the firmware?", "light_lux", ("indoor mode", "studio mode", "night mode", "reading mode")),
        ("Motor speed spikes", "The controller records a burst of speed even though the setting stays constant. Please investigate.", "motor_rpm", ("pump rig", "conveyor rig", "mixer rig", "spindle rig")),
    ),
    "review": (
        ("Request for a supervisor", "Please ask a supervisor to follow up on the way my inquiry was handled.", "Contact channel", ("phone", "live chat", "service desk", "video call")),
        ("Personal data request", "Who is responsible for responding to my formal request for a copy of my personal data?", "Requested records", ("contact history", "consent records", "profile information", "communication preferences")),
        ("Media inquiry", "I am preparing an article and need to contact your press office for an official statement.", "Publication topic", ("staff training", "local recruitment", "accessibility policy", "community partnerships")),
        ("Formal conduct complaint", "I would like a senior member of staff to review a complaint about an interaction.", "Interaction on", ("3 March", "8 April", "11 June", "26 August")),
        ("Consent withdrawal", "I want to withdraw my consent to marketing. Please refer this to the person responsible for privacy.", "Channel", ("phone calls", "SMS messages", "postal offers", "promotional emails")),
        ("Follow-up requested", "I was told I would get a call back. Please have someone look up the earlier conversation.", "Prior contact", ("Monday morning", "last Friday", "Wednesday evening", "last Tuesday")),
        ("Request for official correspondence", "I represent a customer in a dispute. Who accepts formal correspondence on your behalf?", "Reference", ("Matter AZ17", "Matter BK42", "Matter CT20", "Matter DL81")),
        ("Warehouse policy question", "I'm researching your supplier standards. Could you direct my questions to a spokesperson?", "Topic", ("audits", "working hours", "training", "disclosures")),
        ("Privacy contact needed", "Could your data protection officer contact me about a confidentiality concern?", "Preferred response", ("written letter", "scheduled call", "secure message", "email reply")),
        ("Independent review requested", "My previous inquiry covered several departments. I'd like a supervisor to coordinate a single written response.", "Case opened", ("4 May", "8 July", "19 September", "3 November")),
    ),
}


@dataclass(frozen=True)
class Fixture:
    id: str
    subject: str
    body: str
    filename: str | None
    field: str
    value: str
    variant: int

    def attach_to(self, message: EmailMessage) -> None:
        if self.filename is None:
            return
        if self.filename.endswith(".csv"):
            # A repeatable 32-sample burst in a 2,048-point synthetic sensor log.
            start = 850 + self.variant * 17
            baseline = 20 + self.variant * 3
            values = [
                baseline + 1.5 * math.sin(i / 19) + (18 if start <= i < start + 32 else 0)
                for i in range(2048)
            ]
            contents = self.field + "\n" + "".join(f"{v:.2f}\n" for v in values)
            message.add_attachment(contents, subtype="csv", filename=self.filename)
        else:
            record = {self.field: self.value, "subject": self.subject}
            message.add_attachment(json.dumps(record, indent=2).encode(), maintype="application",
                                   subtype="json", filename=self.filename)


def build_pool(team, attached):
    fixtures = []
    for scenario, (subject, request, field, values) in enumerate(SCENARIOS[team]):
        for index, value in enumerate(values):
            variant = scenario * len(values) + index
            filename = None
            if team == "technical":
                details = f"Test condition: {value}."
                if attached:
                    filename = f"{field}_log.csv"
                    details += " Please inspect the attached measurement log for the reported spike."
            else:
                details = f"{field}: {value}."
                if attached:
                    filename = f"{field.lower().replace(' ', '_')}_record.json"
                    details += " I've attached the relevant record from my files."
            fixtures.append(Fixture(
                id=f"{team}-{variant + 1:02}-{'file' if attached else 'plain'}",
                subject=f"{subject} ({value})",
                body=f"Hello,\n\n{request}\n\n{details}\n\nThank you.",
                filename=filename, field=field, value=value, variant=variant,
            ))
    return tuple(fixtures)


POOLS = {team: {attached: build_pool(team, attached) for attached in (False, True)}
         for team in SCENARIOS}
BY_ID = {fixture.id: fixture for groups in POOLS.values() for fixtures in groups.values() for fixture in fixtures}
