"""Teams the classifier can choose from. Each needs a mailbox in utilities.mailpit."""

# The classifier prompt uses these descriptions word for word.
# Each starts with the one rule that decides ownership; the examples after it only illustrate.
TEAMS = {
    "billing": "owns MONEY: charges, double charges, invoices, refunds, credits, fees, cancellation charges.",
    "orders": "owns PHYSICAL GOODS AND SHIPPING: late, missing, damaged or wrong items, tracking, "
    "delivery address, sending items back for return or exchange.",
    "technical": "owns a DEVICE OR APP THAT DOES NOT WORK: crashes, errors, freezes, wrong or missing readings, "
    "sync, export, login, connectivity, performance.",
}

# The model labels issues with these words instead of team names: a label that says what it means
# is easier for a small model to pick than a department name.
ISSUE_LABELS = {"money": "billing", "delivery_or_item": "orders", "device_or_app": "technical"}

# Issues that always need a person, whatever else the email contains. They are issue labels rather
# than a separate flag because the small model ignored a separate flag but labels issues reliably.
# The "Not:" part names the closest harmless case so it keeps its normal label.
SENSITIVE_LABELS = {
    "personal_data": "customer wants their stored data or records deleted, or sent or handed to another "
    "person or address. Not: an export or sync inside the app that fails. "
    "Not: the customer attaching or sharing their own file, log or receipt with us.",
    "legal_or_escalation": "lawyer, legal action, regulator, final warning, threat to escalate. "
    "Not: plain frustration or a bad review.",
}

# Complaints the classifier can't place go to Manual Review.
FALLBACK_TEAM = "review"
