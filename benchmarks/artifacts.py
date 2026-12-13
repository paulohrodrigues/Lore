"""Backwards compatible entry point for the offline experiments."""

from lore.artifacts import (
    MANIFEST,
    VARIANTS,
    inputs,
    main,
    provision,
    verify,
    verify_variant,
)

__all__ = ["MANIFEST", "VARIANTS", "inputs", "provision", "verify", "verify_variant"]

if __name__ == "__main__":
    main()
