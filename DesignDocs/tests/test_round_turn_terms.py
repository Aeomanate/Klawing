from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GDD = (ROOT / "data" / "source" / "GDD.md").read_text(encoding="utf-8")
TDD = (ROOT / "data" / "source" / "TDD.md").read_text(encoding="utf-8")


def test_player_turns_are_not_described_as_personal_rounds() -> None:
    gdd = GDD.lower()
    forbidden = (
        "на своём раунде",
        "на раунде соперника",
        "следующего собственного раунда",
        "с начала собственного раунда",
        "в начале своего раунда",
        "в начале собственного раунда",
    )
    assert all(term not in gdd for term in forbidden)
    required = (
        "на своём ходу игрок выбирает цель",
        "на ходу соперника может уворачиваться",
        "с начала собственного хода до следующего собственного хода",
        "в начале своего хода",
        "в начале собственного хода",
    )
    assert all(term in gdd for term in required)
    assert "Обе кисти работают от начала собственного хода до следующего собственного хода" in TDD
    assert "Обе кисти работают от начала собственного раунда" not in TDD
