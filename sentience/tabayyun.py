"""Fail-closed execution gate for claims that have not been directly verified.

Source reputation is intentionally absent from this API: it is not claim evidence.
Independent claim support may be supplied only by a caller that has already checked
that the evidence refers to this exact claim and is genuinely independent.
"""


class TabayyunGate:
    """Authorize irreversible actions only after claim-specific verification."""

    @staticmethod
    def allows_irreversible_action(
        *,
        irreversible: bool = True,
        directly_verified: bool,
        independent_claim_support: bool = False,
    ) -> bool:
        """Return whether an irreversible action is authorized.

        Reversible exploration may proceed with a provisional hypothesis. An
        irreversible action requires direct verification or independently
        corroborated evidence for the exact claim. Historical source reliability
        is deliberately not accepted as an argument.
        """
        if not irreversible:
            return True
        return bool(directly_verified or independent_claim_support)
