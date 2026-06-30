"""Known Gemini free-tier rate limits.

Source of truth: live quota data from 429 RESOURCE_EXHAUSTED responses
(they include `quotaValue`). Public docs point users to AI Studio without
listing numbers, and third-party trackers drift over time (Google cut
quotas by 50-80% in December 2025).

Verified from a real 429 on this project:
  quotaId: GenerateRequestsPerDayPerProjectPerModel-FreeTier
  model: gemini-2.5-flash
  quotaValue: 20

So RPD for gemini-2.5-flash on Free Tier is 20 per day (per project),
not the 250 some trackers report. RPM/TPM are best-guess — the bot
rarely hits them because RPD runs out first. Update from the next
429 you see on a different model if numbers look off.
"""

# model id → (RPM, TPM, RPD)
FREE_TIER_LIMITS = {
    'gemini-2.5-flash':      {'rpm': 10,  'tpm': 250_000, 'rpd': 20},    # verified from live 429
    'gemini-2.5-flash-lite': {'rpm': 15,  'tpm': 250_000, 'rpd': 1000},  # best-guess
    'gemini-2.5-pro':        {'rpm': 5,   'tpm': 250_000, 'rpd': 100},   # best-guess
    'gemini-2.0-flash':      {'rpm': 15,  'tpm': 1_000_000, 'rpd': 200}, # best-guess
}


def get_limits(model: str) -> dict | None:
    """Returns dict with rpm/tpm/rpd for a known model, or None if unknown."""
    # accept aliases like "gemini-2.5-flash-preview" etc. by prefix match
    for key, limits in FREE_TIER_LIMITS.items():
        if model == key or model.startswith(key):
            return limits
    return None
