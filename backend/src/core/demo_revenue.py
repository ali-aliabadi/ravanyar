"""Exact whole-rial splits for pre-launch simulations."""


def split_test_subtotal(subtotal: int, platform_basis_points: int) -> tuple[int, int]:
    platform = (subtotal * platform_basis_points + 5000) // 10000
    return platform, subtotal - platform
