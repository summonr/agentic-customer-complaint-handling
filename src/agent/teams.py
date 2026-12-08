"""Teams the classifier can choose from. Each needs a mailbox in utilities.mailpit."""

# The classifier prompt uses these descriptions word for word.
TEAMS = {
    "billing": "ONLY payment and account issues: invoices, charges, refunds, credits, disputes, "
    "double-charging, unexpected fees, cancellation charges. EXCLUDE delivery, bugs, features.",
    "orders": "ONLY physical item and shipment problems: late/missing/damaged items, wrong items shipped, "
    "tracking, delivery address changes, returns/exchanges, receiving delivery. EXCLUDE billing disputes and app bugs.",
    "technical": "ONLY product or device problems: app crashes, bugs, broken features, login failures, "
    "error messages, connectivity issues, performance. EXCLUDE billing and shipping problems.",
}

# Complaints the classifier can't place go to Manual Review.
FALLBACK_TEAM = "review"
