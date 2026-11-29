"""Tests for language-independent semantic table classification."""

from bs4 import BeautifulSoup

from build_docs import calculate_column_widths, classify_table


def make_table(html: str):
    soup = BeautifulSoup(html, "html.parser")
    return soup.find("table")


def test_classifies_english_glossary_headers() -> None:
    table = make_table("<table><tr><th>Term</th><th>Definition</th></tr></table>")
    assert classify_table(table) == "glossary"


def test_classifies_english_parameter_headers() -> None:
    table = make_table(
        "<table><tr><th>Parameter</th><th>Value</th><th>Description</th></tr></table>"
    )
    assert classify_table(table) == "parameters"


def test_explicit_table_kind_takes_precedence() -> None:
    table = make_table(
        '<table data-table-kind="reference"><tr><th>Term</th><th>Definition</th></tr></table>'
    )
    assert classify_table(table) == "reference"


def test_every_column_in_a_table_has_equal_width() -> None:
    table = make_table("<table><tr><th>Menu command</th><th>Action</th></tr></table>")
    assert calculate_column_widths(table, 2) == [50.0, 50.0]
    assert calculate_column_widths(table, 6) == [16.667] * 6


def test_menu_command_and_action_columns_are_classified_and_equal():
    table = make_table("<table><tr><th>Команда меню</th><th>Действие</th></tr><tr><td>Выход</td><td>Закрыть приложение</td></tr></table>")
    assert classify_table(table) == "menu-actions"
    assert calculate_column_widths(table, 2) == [50.0, 50.0]


def test_nine_column_gdd_config_table_is_parameters():
    table = BeautifulSoup("""<table><tr><th>Параметр</th><th>JSON key</th><th>Ед.</th><th>Значение</th><th>Диапазон изменения</th><th>Сторона</th><th>Изменение</th><th>Эффект для игрока</th><th>Зачем менять</th></tr><tr><td>Ход</td><td><code>TurnDurationSeconds</code></td><td>сек</td><td>30</td><td>1–60</td><td>Сервер</td><td>Старт</td><td>Время хода</td><td>Темп</td></tr></table>""", "html.parser").table
    assert classify_table(table) == "parameters"


def test_four_by_two_issue_card_is_issue():
    table = BeautifulSoup("""<table><tr><td>Проблема</td><td>Описание</td></tr><tr><td>Вопрос</td><td>Вопрос</td></tr><tr><td>Обсуждение</td><td>Обсуждение</td></tr><tr><td>Итог</td><td>Итог</td></tr></table>""", "html.parser").table
    assert classify_table(table) == "issue"


def test_parameter_tables_use_compact_metadata_widths():
    table = BeautifulSoup("<table><tr><th>Параметр</th><th>JSON key</th><th>Ед.</th><th>Значение</th><th>Диапазон изменения</th><th>Сторона</th><th>Изменение</th><th>Эффект для игрока</th><th>Зачем менять / какое ощущение искать</th></tr></table>", "html.parser").table
    widths = calculate_column_widths(table, 9)
    assert len(widths) == 9
    assert abs(sum(widths) - 100) < 0.05
    assert max(widths) - min(widths) > 5
    assert widths[7] > widths[2] and widths[8] > widths[2]



def test_parameter_widths_follow_each_table_content():
    short_key = make_table("""<table>
      <tr><th>Параметр</th><th>JSON key</th><th>Ед.</th><th>Значение</th><th>Диапазон изменения</th><th>Сторона</th><th>Изменение</th><th>Эффект для игрока</th><th>Зачем менять / какое ощущение искать</th></tr>
      <tr><td>Длительность раунда</td><td>RoundSeconds</td><td>сек</td><td>60</td><td>1–120</td><td>Сервер</td><td>Старт</td><td>Ограничивает длительность полного раунда.</td><td>Проверять темп матча.</td></tr>
    </table>""")
    long_key = make_table("""<table>
      <tr><th>Параметр</th><th>JSON key</th><th>Ед.</th><th>Значение</th><th>Диапазон изменения</th><th>Сторона</th><th>Изменение</th><th>Эффект для игрока</th><th>Зачем менять / какое ощущение искать</th></tr>
      <tr><td>Длительность раунда</td><td>VeryLongRoundDurationConfigurationIdentifier</td><td>сек</td><td>60</td><td>1–120</td><td>Сервер</td><td>Старт</td><td>Ограничивает длительность полного раунда.</td><td>Проверять темп матча.</td></tr>
    </table>""")
    short_widths = calculate_column_widths(short_key, 9)
    long_widths = calculate_column_widths(long_key, 9)
    assert long_widths[1] > short_widths[1]
    assert short_widths[7] > short_widths[2] * 2
    assert short_widths[8] > short_widths[3] * 2
    assert abs(sum(short_widths) - 100) < 0.05
    assert abs(sum(long_widths) - 100) < 0.05
