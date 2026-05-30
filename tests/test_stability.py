"""Stability tests targeting low-coverage paths and tricky edge cases."""

from __future__ import annotations

from datetime import date, time, timedelta
from decimal import Decimal

import pytest

import blind_prompt_kit.io as io_module
from blind_prompt_kit import (
    ChoiceInput,
    InteractionContext,
    KeyValueViewer,
    ListViewer,
    LongTextReader,
    MultiSelectInput,
    SummaryField,
    TableColumn,
    TableViewer,
    TextDisplay,
    TreeNavigator,
    TreeNode,
)
from blind_prompt_kit.choices import EnumInput, coerce_choices, default_page_size
from blind_prompt_kit.commands import Command
from blind_prompt_kit.core import PromptFrame
from blind_prompt_kit.exceptions import StepBack, StepSkip
from blind_prompt_kit.forms import FormField, NonlinearForm, SequentialForm, Wizard, WizardSection
from blind_prompt_kit.io import NullTextIO, prompt_handler, prompt_handler_var, read_prompt
from blind_prompt_kit.matching import normalize_text, rank_choices
from blind_prompt_kit.models import Choice
from blind_prompt_kit.numbers import DecimalInput, IntegerInput, YesNoInput, render_decimal
from blind_prompt_kit.temporal import (
    parse_date_text,
    parse_duration_text,
    parse_time_text,
    render_date,
    render_time,
)
from blind_prompt_kit.tree import FilePicker

from .test_support import FakeIO, ScriptedComponent


# ---------------------------------------------------------------------------
# default_page_size and coerce_choices
# ---------------------------------------------------------------------------


def test_default_page_size_covers_all_tiers():
    assert default_page_size(1) == 1
    assert default_page_size(9) == 9
    assert default_page_size(10) == 7
    assert default_page_size(25) == 7
    assert default_page_size(26) == 5
    assert default_page_size(100) == 5


def test_coerce_choices_preserves_choice_objects_and_wraps_strings():
    existing = Choice(label="A", value=1)
    result = coerce_choices([existing, "B"])
    assert result[0] is existing
    assert result[1].label == "B"
    assert result[1].value == "B"


# ---------------------------------------------------------------------------
# ChoiceInput — navigation and edge cases
# ---------------------------------------------------------------------------


def test_choice_input_first_and_last_navigation():
    options = [f"Item {i}" for i in range(1, 10)]
    io = FakeIO(["last", "first", "1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("Items.", options, page_size=3).run(context)
    assert result == "Item 1"
    assert any("Items 7 to 9" in line for line in io.outputs)
    assert any("Items 1 to 3" in line for line in io.outputs)


def test_choice_input_large_list_announces_differently():
    options = [f"Option {i}" for i in range(1, 30)]
    io = FakeIO(["1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("Big.", options).run(context)
    assert result == "Option 1"
    assert any("Type part of the name" in line for line in io.outputs)


def test_choice_input_medium_list_announces_with_list_hint():
    options = [f"Thing {i}" for i in range(1, 15)]
    io = FakeIO(["1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("Medium.", options).run(context)
    assert result == "Thing 1"
    assert any("Type to match" in line for line in io.outputs)


def test_choice_input_pick_command_valid_and_invalid():
    options = ["Alpha", "Beta", "Gamma"]
    io = FakeIO(["pick 99", "pick 2"])
    context = InteractionContext(io=io)
    result = ChoiceInput("Pick.", options).run(context)
    assert result == "Beta"
    assert "Beta selected." in io.outputs
    assert "Pick a listed number or name." in io.errors


def test_choice_input_no_match_shows_error_and_retries():
    io = FakeIO(["xyzzy", "1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("City.", ["Austin", "Boston"]).run(context)
    assert result == "Austin"
    assert any('No matches for "xyzzy"' in e for e in io.errors)


def test_choice_input_single_fuzzy_match_declined_then_picks():
    options = ["Seattle", "Portland"]
    io = FakeIO(["seat", "no", "1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("City.", options).run(context)
    assert result == "Seattle"


def test_choice_input_selects_by_display_text_spoken():
    # label "New Yorker" substring-matches "new york", but isn't equal to it;
    # spoken "New York" IS equal — exercises the display_text() branch in select_by_token.
    choices = [
        Choice(label="New Yorker", value="ny", spoken="New York"),
        Choice(label="Portland", value="pdx"),
    ]
    io = FakeIO(["new york"])
    context = InteractionContext(io=io)
    result = ChoiceInput("City.", choices).run(context)
    assert result == "ny"


def test_choice_input_filter_and_match_commands():
    options = ["Austin", "Boston", "Charleston", "Denver"]
    io_filter = FakeIO(["filter bos", "1"])
    result = ChoiceInput("City.", options).run(InteractionContext(io=io_filter))
    assert result == "Boston"

    io_match = FakeIO(["match char", "1"])
    result2 = ChoiceInput("City.", options).run(InteractionContext(io=io_match))
    assert result2 == "Charleston"


def test_choice_input_page_command():
    options = [f"Item {i}" for i in range(1, 20)]
    io = FakeIO(["page 3", "1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("Items.", options, page_size=3).run(context)
    assert result == "Item 7"


def test_choice_input_blank_with_no_default_fails():
    io = FakeIO(["", "1"])
    context = InteractionContext(io=io)
    result = ChoiceInput("Pick.", ["Alpha", "Beta"]).run(context)
    assert result == "Alpha"
    assert "Pick a number or name." in io.errors


def test_enum_input_help_falls_back_when_no_descriptions():
    choices = [Choice(label="A", value=1), Choice(label="B", value=2)]
    enum = EnumInput("Pick.", choices)
    help_text = enum.help()
    assert "number or name" in help_text


# ---------------------------------------------------------------------------
# MultiSelectInput — edge cases
# ---------------------------------------------------------------------------


def test_multi_select_empty_options_returns_empty_list():
    io = FakeIO([])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Nothing.", []).run(context)
    assert result == []


def test_multi_select_already_selected_item():
    io = FakeIO(["1", "1", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Pick.", ["Alpha", "Beta"]).run(context)
    assert result == ["Alpha"]
    assert "Alpha already selected." in io.outputs


def test_multi_select_remove_by_number():
    io = FakeIO(["1", "2", "remove 1", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Pick.", ["Alpha", "Beta", "Gamma"]).run(context)
    assert result == ["Beta"]
    assert "Alpha removed. 1 selected." in io.outputs


def test_multi_select_remove_nonexistent():
    io = FakeIO(["1", "remove 99", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Pick.", ["Alpha", "Beta"]).run(context)
    assert result == ["Alpha"]
    assert "Select a chosen item to remove." in io.errors


def test_multi_select_text_narrows_to_multiple():
    options = ["Alpha Centauri", "Alpha Dog", "Beta", "Gamma"]
    io = FakeIO(["alpha", "1", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Stars.", options).run(context)
    assert "Alpha Centauri" in result
    assert "2 matches." in io.outputs


def test_multi_select_unmatched_text_fails():
    io = FakeIO(["xyzzy", "1", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Pick.", ["Alpha", "Beta"]).run(context)
    assert result == ["Alpha"]
    assert "Pick a listed number or name." in io.errors


def test_multi_select_next_prev_navigation():
    options = [f"Item {i}" for i in range(1, 8)]
    io = FakeIO(["list", "next", "prev", "1", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Items.", options, page_size=3).run(context)
    assert "Item 1" in result


def test_multi_select_status_and_summary_commands():
    io = FakeIO(["1", "status", "summary", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Pick.", ["Alpha", "Beta"]).run(context)
    assert result == ["Alpha"]
    assert "Selected: Alpha." in io.outputs


def test_multi_select_out_of_range_number():
    io = FakeIO(["99", "1", "done"])
    context = InteractionContext(io=io)
    result = MultiSelectInput("Pick.", ["Alpha", "Beta"]).run(context)
    assert result == ["Alpha"]
    assert "Pick a listed number or name." in io.errors


# ---------------------------------------------------------------------------
# ListViewer — missing branches
# ---------------------------------------------------------------------------


def test_list_viewer_count_first_last_and_item_commands():
    io = FakeIO(["count", "last", "first", "item 1", ""])
    context = InteractionContext(io=io)
    ListViewer("Numbers", ["one", "two", "three", "four"], page_size=2).run(context)
    assert "4 items." in io.outputs
    assert "one" in io.outputs


def test_list_viewer_item_out_of_range():
    io = FakeIO(["item 99", ""])
    context = InteractionContext(io=io)
    ListViewer("Items", ["Alpha"]).run(context)
    assert "Item number out of range." in io.errors


def test_list_viewer_no_pick_rejects_arbitrary_text():
    io = FakeIO(["random text", ""])
    context = InteractionContext(io=io)
    ListViewer("Items", ["Alpha", "Beta"]).run(context)
    assert "Use list commands here." in io.errors


def test_list_viewer_pick_invalid_number():
    io = FakeIO(["99", "1"])
    context = InteractionContext(io=io)
    result = ListViewer("Items", ["Alpha", "Beta"], allow_pick=True).run(context)
    assert result == "Alpha"
    assert "Pick a listed number." in io.errors


def test_list_viewer_empty_items():
    io = FakeIO([""])
    context = InteractionContext(io=io)
    ListViewer("Empty", []).run(context)
    assert any("No items." in line for line in io.outputs)


def test_list_viewer_filter_no_match():
    io = FakeIO(["find xyzzy", ""])
    context = InteractionContext(io=io)
    ListViewer("Items", ["Alpha", "Beta"]).run(context)
    assert any('No matches for "xyzzy"' in line for line in io.outputs)


# ---------------------------------------------------------------------------
# LongTextReader — missing branches
# ---------------------------------------------------------------------------


def test_long_text_reader_full_command():
    text = "Part one.\n\nPart two.\n\nPart three."
    io = FakeIO(["full", ""])
    context = InteractionContext(io=io)
    LongTextReader("Article", text=text).run(context)
    assert text in io.outputs


def test_long_text_reader_jump_command():
    text = "P1.\n\nP2.\n\nP3."
    io = FakeIO(["jump 3", ""])
    context = InteractionContext(io=io)
    LongTextReader("Text", text=text).run(context)
    assert any("P3." in line for line in io.outputs)


def test_long_text_reader_first_and_last():
    text = "P1.\n\nP2.\n\nP3."
    io = FakeIO(["last", "first", ""])
    context = InteractionContext(io=io)
    LongTextReader("Text", text=text).run(context)
    assert any("P3." in line for line in io.outputs)
    assert any("P1." in line for line in io.outputs)


def test_long_text_reader_mode_switching():
    text = "Sentence one. Sentence two. Sentence three."
    io = FakeIO(["sentence mode", "next", "line mode", ""])
    context = InteractionContext(io=io)
    LongTextReader("Doc", text=text).run(context)
    assert any("Sentence 1" in line for line in io.outputs)


def test_long_text_reader_more_and_less():
    text = "P1.\n\nP2.\n\nP3.\n\nP4."
    io = FakeIO(["more", "less", ""])
    context = InteractionContext(io=io)
    LongTextReader("Text", text=text, chunk_size=1).run(context)


def test_long_text_reader_find_no_match():
    text = "Only paragraph here."
    io = FakeIO(["find xyzzy", ""])
    context = InteractionContext(io=io)
    LongTextReader("Doc", text=text).run(context)
    assert any('No matches for "xyzzy"' in line for line in io.outputs)


def test_long_text_reader_unknown_input_error():
    text = "P1.\n\nP2."
    io = FakeIO(["random stuff", ""])
    context = InteractionContext(io=io)
    LongTextReader("Doc", text=text).run(context)
    assert any("Use reading commands" in e for e in io.errors)


def test_long_text_reader_close_exits():
    text = "Just one paragraph."
    io = FakeIO(["close"])
    context = InteractionContext(io=io)
    LongTextReader("Doc", text=text).run(context)


# ---------------------------------------------------------------------------
# TableViewer — missing branches
# ---------------------------------------------------------------------------


def test_table_viewer_empty_rows_exits_immediately():
    io = FakeIO([])
    context = InteractionContext(io=io)
    TableViewer("Orders", rows=[]).run(context)
    assert any("No rows." in line for line in io.outputs)


def test_table_viewer_next_prev_and_row_navigation():
    rows = [{"name": "Alice"}, {"name": "Bob"}, {"name": "Charlie"}]
    io = FakeIO(["next", "prev", "row 3", ""])
    context = InteractionContext(io=io)
    TableViewer("People", rows=rows).run(context)
    assert any("Bob" in line for line in io.outputs)
    assert any("Alice" in line for line in io.outputs)
    assert any("Charlie" in line for line in io.outputs)


def test_table_viewer_auto_columns_from_first_row():
    rows = [{"status": "Active", "count": 5}]
    io = FakeIO(["columns", ""])
    context = InteractionContext(io=io)
    TableViewer("Report", rows=rows).run(context)
    assert any("status" in line and "count" in line for line in io.outputs)


def test_table_viewer_cell_invalid_format():
    rows = [{"status": "OK"}]
    columns = [TableColumn(name="status")]
    io = FakeIO(["cell bad", ""])
    context = InteractionContext(io=io)
    TableViewer("T", rows=rows, columns=columns).run(context)
    assert "Use cell row 2 total." in io.errors


def test_table_viewer_unknown_text_error():
    rows = [{"status": "OK"}]
    columns = [TableColumn(name="status")]
    io = FakeIO(["random text here", ""])
    context = InteractionContext(io=io)
    TableViewer("T", rows=rows, columns=columns).run(context)
    assert any("Use table commands" in e for e in io.errors)


def test_table_viewer_row_renders_without_focus():
    rows = [{"x": 1, "y": 2}]
    io = FakeIO([""])
    context = InteractionContext(io=io)
    TableViewer("Grid", rows=rows).run(context)
    assert any("x 1" in line for line in io.outputs)


# ---------------------------------------------------------------------------
# SequentialForm — edge cases
# ---------------------------------------------------------------------------


def test_sequential_form_resolve_field_exhaustive():
    form = SequentialForm(
        title="Test",
        fields=[
            FormField(name="alpha", label="Alpha", component=ScriptedComponent([])),
            FormField(name="beta", label="Beta", component=ScriptedComponent([])),
        ],
        confirm=False,
    )
    assert form.resolve_field("1") == 0
    assert form.resolve_field("2") == 1
    assert form.resolve_field("alpha") == 0
    assert form.resolve_field("beta") == 1
    assert form.resolve_field("99") is None
    assert form.resolve_field("unknown") is None


def test_sequential_form_optional_field_skip():
    io = FakeIO([])
    context = InteractionContext(io=io)
    form = SequentialForm(
        title="Form",
        fields=[
            FormField(name="name", component=ScriptedComponent(["Alice"]), label="Name"),
            FormField(name="notes", component=ScriptedComponent([StepSkip()]), label="Notes", optional=True),
        ],
        confirm=False,
    )
    result = form.run(context)
    assert result["name"] == "Alice"
    assert result["notes"] is None


def test_sequential_form_skip_required_field_retries():
    io = FakeIO([])
    context = InteractionContext(io=io)
    form = SequentialForm(
        title="Form",
        fields=[
            FormField(name="name", component=ScriptedComponent([StepSkip(), "Bob"]), label="Name"),
        ],
        confirm=False,
    )
    result = form.run(context)
    assert result["name"] == "Bob"
    assert "This field cannot be blank." in io.errors


def test_sequential_form_back_during_confirm_reruns_last_field():
    io = FakeIO(["no", "back", "yes"])
    context = InteractionContext(io=io)
    form = SequentialForm(
        title="Trip",
        fields=[
            FormField(name="destination", component=ScriptedComponent(["Boston"]), label="Destination"),
            FormField(name="seat", component=ScriptedComponent(["Window", "Aisle"]), label="Seat"),
        ],
        confirm=True,
    )
    result = form.run(context)
    assert result == {"destination": "Boston", "seat": "Aisle"}


def test_sequential_form_invalid_change_in_confirm():
    io = FakeIO(["no", "change 99", "no", "change 1", "yes"])
    context = InteractionContext(io=io)
    form = SequentialForm(
        title="Form",
        fields=[
            FormField(name="city", component=ScriptedComponent(["Boston", "Chicago"]), label="City"),
        ],
        confirm=True,
    )
    result = form.run(context)
    assert result["city"] == "Chicago"
    assert "Choose a listed field." in io.errors


def test_sequential_form_say_change_and_field_error():
    io = FakeIO(["no", "nonsense", "no", "change 1", "yes"])
    context = InteractionContext(io=io)
    form = SequentialForm(
        title="Form",
        fields=[
            FormField(name="city", component=ScriptedComponent(["Boston", "Chicago"]), label="City"),
        ],
        confirm=True,
    )
    result = form.run(context)
    assert "Say change and a field number or name." in io.errors


# ---------------------------------------------------------------------------
# NonlinearForm — missing branches
# ---------------------------------------------------------------------------


def test_nonlinear_form_resolve_field_exhaustive():
    form = NonlinearForm(
        title="Test",
        fields=[
            FormField(name="name", label="Name", component=ScriptedComponent([])),
            FormField(name="email", label="Email", component=ScriptedComponent([])),
        ],
    )
    assert form.resolve_field("1") == 0
    assert form.resolve_field("email") == 1
    assert form.resolve_field("99") is None
    assert form.resolve_field("bogus") is None


def test_nonlinear_form_field_by_direct_number():
    io = FakeIO(["1", "done"])
    context = InteractionContext(io=io)
    form = NonlinearForm(
        title="Booking",
        fields=[FormField(name="city", component=ScriptedComponent(["Berlin"]), label="City")],
    )
    result = form.run(context)
    assert result == {"city": "Berlin"}


def test_nonlinear_form_unknown_input_errors():
    io = FakeIO(["bogus xyz entry", "done"])
    context = InteractionContext(io=io)
    form = NonlinearForm(
        title="Form",
        fields=[FormField(name="city", component=ScriptedComponent(["Berlin"]), label="City")],
    )
    form.run(context)
    assert "Say a field number, field name, summary, or done." in io.errors


# ---------------------------------------------------------------------------
# FormField.render
# ---------------------------------------------------------------------------


def test_form_field_render_covers_all_branches():
    plain = FormField(name="x", component=ScriptedComponent([]))
    with_renderer = FormField(name="x", component=ScriptedComponent([]), renderer=lambda v: f"${v}")
    assert plain.render(None) == "blank"
    assert plain.render("") == "blank"
    assert plain.render(42) == "42"
    assert with_renderer.render(10) == "$10"


# ---------------------------------------------------------------------------
# TreeNavigator — edge cases
# ---------------------------------------------------------------------------


def test_tree_navigator_open_on_leaf_says_no_children():
    tree = TreeNode(label="Root", children=(TreeNode(label="File", value="file"),))
    io = FakeIO(["open 1", "pick 1"])
    context = InteractionContext(io=io)
    result = TreeNavigator(root=tree).run(context)
    assert result is not None
    assert result.value == "file"
    assert "File has no children." in io.outputs


def test_tree_navigator_done_returns_none():
    tree = TreeNode(label="Root", children=(TreeNode(label="Item", value="item"),))
    io = FakeIO([""])
    context = InteractionContext(io=io)
    result = TreeNavigator(root=tree).run(context)
    assert result is None


def test_tree_navigator_close_returns_none():
    tree = TreeNode(label="Root", children=(TreeNode(label="Item", value="item"),))
    io = FakeIO(["close"])
    context = InteractionContext(io=io)
    result = TreeNavigator(root=tree).run(context)
    assert result is None


def test_tree_navigator_open_invalid_number():
    tree = TreeNode(label="Root", children=(TreeNode(label="Alpha", value="a"),))
    io = FakeIO(["open 99", "1"])
    context = InteractionContext(io=io)
    result = TreeNavigator(root=tree).run(context)
    assert result is not None
    assert "Pick a listed child." in io.errors


def test_tree_navigator_unrecognized_text_falls_back_to_name_match():
    tree = TreeNode(
        label="Root",
        children=(
            TreeNode(label="Projects", children=(TreeNode(label="Alpha", value="a"),)),
        ),
    )
    io = FakeIO(["projects", "1"])
    context = InteractionContext(io=io)
    result = TreeNavigator(root=tree).run(context)
    assert result is not None
    assert result.value == "a"


def test_tree_navigator_unrecognized_text_no_match_errors():
    tree = TreeNode(label="Root", children=(TreeNode(label="Alpha", value="a"),))
    io = FakeIO(["xyzzy", "1"])
    context = InteractionContext(io=io)
    result = TreeNavigator(root=tree).run(context)
    assert result is not None
    assert "Use open or pick with a listed item." in io.errors


def test_tree_navigator_list_command():
    tree = TreeNode(label="Root", children=(TreeNode(label="Alpha", value="a"),))
    io = FakeIO(["list", "1"])
    context = InteractionContext(io=io)
    TreeNavigator(root=tree).run(context)
    assert any("Alpha" in line for line in io.outputs)


# ---------------------------------------------------------------------------
# FilePicker — missing branches
# ---------------------------------------------------------------------------


def test_file_picker_open_then_pick_by_name(tmp_path):
    sub = tmp_path / "docs"
    sub.mkdir()
    (sub / "readme.txt").write_text("hi", encoding="utf-8")

    io = FakeIO(["open 1", "readme.txt"])
    context = InteractionContext(io=io)
    result = FilePicker(root=tmp_path).run(context)
    assert result is not None
    assert result.path.name == "readme.txt"


def test_file_picker_pick_directory_when_not_allowed(tmp_path):
    subdir = tmp_path / "subdir"
    subdir.mkdir()
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")

    io = FakeIO(["pick 1", "pick 2"])
    context = InteractionContext(io=io)
    result = FilePicker(root=tmp_path).run(context)
    assert result is not None
    assert "Pick a file, not a directory." in io.errors


def test_file_picker_done_returns_none(tmp_path):
    (tmp_path / "a.txt").write_text("x", encoding="utf-8")
    io = FakeIO(["done"])
    context = InteractionContext(io=io)
    result = FilePicker(root=tmp_path).run(context)
    assert result is None


def test_file_picker_open_non_directory_fails(tmp_path):
    (tmp_path / "file.txt").write_text("x", encoding="utf-8")
    io = FakeIO(["open 1", "pick 1"])
    context = InteractionContext(io=io)
    result = FilePicker(root=tmp_path).run(context)
    assert result is not None
    assert "Pick a listed directory to open." in io.errors


# ---------------------------------------------------------------------------
# IntegerInput / DecimalInput / YesNoInput — error messages and defaults
# ---------------------------------------------------------------------------


def test_integer_input_no_bounds():
    io = FakeIO(["abc", "42"])
    context = InteractionContext(io=io)
    result = IntegerInput("Number?").run(context)
    assert result == 42
    assert "Enter a whole number." in io.errors


def test_integer_input_only_minimum():
    io = FakeIO(["0", "5"])
    context = InteractionContext(io=io)
    result = IntegerInput("Number?", minimum=1).run(context)
    assert result == 5
    assert "Enter a whole number of at least 1." in io.errors


def test_integer_input_only_maximum():
    io = FakeIO(["100", "5"])
    context = InteractionContext(io=io)
    result = IntegerInput("Number?", maximum=10).run(context)
    assert result == 5
    assert "Enter a whole number no greater than 10." in io.errors


def test_integer_input_default():
    io = FakeIO([""])
    context = InteractionContext(io=io)
    result = IntegerInput("Number?", default=7).run(context)
    assert result == 7


def test_decimal_input_no_bounds():
    io = FakeIO(["bad", "3.14"])
    context = InteractionContext(io=io)
    result = DecimalInput("Amount?").run(context)
    assert result == Decimal("3.14")
    assert "Enter a number." in io.errors


def test_decimal_input_only_minimum():
    io = FakeIO(["0.5", "2.0"])
    context = InteractionContext(io=io)
    result = DecimalInput("Amount?", minimum=Decimal("1")).run(context)
    assert result == Decimal("2.0")
    assert "Enter a number of at least 1." in io.errors


def test_decimal_input_only_maximum():
    io = FakeIO(["10.0", "2.0"])
    context = InteractionContext(io=io)
    result = DecimalInput("Amount?", maximum=Decimal("5")).run(context)
    assert result == Decimal("2.0")
    assert "Enter a number no greater than 5." in io.errors


def test_decimal_input_default():
    io = FakeIO([""])
    context = InteractionContext(io=io)
    result = DecimalInput("Amount?", default=Decimal("9.99")).run(context)
    assert result == Decimal("9.99")


def test_yes_no_input_no_default_requires_explicit_answer():
    io = FakeIO(["", "maybe", "yes"])
    context = InteractionContext(io=io)
    result = YesNoInput("Proceed?").run(context)
    assert result is True
    assert "Answer yes or no." in io.errors


def test_render_decimal_strips_trailing_zeros():
    assert render_decimal(Decimal("2.500")) == "2.5"
    assert render_decimal(Decimal("3.0")) == "3"
    assert render_decimal(Decimal("0.10")) == "0.1"


# ---------------------------------------------------------------------------
# temporal.py — parsing edge cases
# ---------------------------------------------------------------------------


def test_parse_date_text_this_weekday():
    reference = date(2026, 4, 10)  # Friday = weekday 4
    result, error = parse_date_text("this friday", reference=reference)
    assert error is None
    assert result == reference


def test_parse_date_text_invalid_weekday_in_relative():
    result, error = parse_date_text("next notaday", reference=date(2026, 4, 10))
    assert result is None
    assert error is not None


def test_parse_date_text_named_month_with_year():
    result, error = parse_date_text("March 15 2025")
    assert error is None
    assert result == date(2025, 3, 15)


def test_parse_date_text_invalid_calendar_date():
    result, error = parse_date_text("February 30 2026")
    assert result is None
    assert error is not None


def test_parse_date_text_ambiguous_numeric():
    result, error = parse_date_text("04/05/2026")
    assert result is None
    assert error is not None
    assert "ambiguous" in error


def test_parse_time_midnight():
    value, error = parse_time_text("midnight")
    assert error is None
    assert value == time(hour=0)


def test_parse_time_24_hour():
    value, error = parse_time_text("15:30")
    assert error is None
    assert value is not None
    assert value.hour == 15
    assert value.minute == 30


def test_parse_duration_shorthand_hours_and_minutes():
    result, error = parse_duration_text("2h30m")
    assert error is None
    assert result == timedelta(hours=2, minutes=30)


def test_parse_duration_invalid():
    result, error = parse_duration_text("not a duration")
    assert result is None
    assert error is not None


def test_render_date_and_time():
    assert render_date(date(2026, 1, 5)) == "January 5, 2026"
    assert render_time(time(15, 30)) == "3:30 PM"
    assert render_time(time(0, 0)) == "12 AM"
    assert render_time(time(12, 0)) == "12 PM"


# ---------------------------------------------------------------------------
# LargeTextInput — required + blank edge cases
# ---------------------------------------------------------------------------


def test_large_text_input_blank_line_done_required_rejects_empty():
    from blind_prompt_kit.text import LargeTextInput

    io = FakeIO(["", "some content", ""])
    context = InteractionContext(io=io)
    result = LargeTextInput("Notes.", blank_line_done=True, required=True).run(context)
    assert result == "some content"
    assert "This field cannot be blank." in io.errors


def test_large_text_input_terminator_required_rejects_empty():
    from blind_prompt_kit.text import LargeTextInput

    io = FakeIO(["done", "some line", "done"])
    context = InteractionContext(io=io)
    result = LargeTextInput("Notes.", required=True).run(context)
    assert result == "some line"
    assert "This field cannot be blank." in io.errors


def test_large_text_input_custom_terminator():
    from blind_prompt_kit.text import LargeTextInput

    io = FakeIO(["line one", "END"])
    context = InteractionContext(io=io)
    result = LargeTextInput("Notes.", terminator="END").run(context)
    assert result == "line one"


# ---------------------------------------------------------------------------
# matching.py
# ---------------------------------------------------------------------------


def test_rank_choices_empty_query_returns_all():
    choices = [Choice(label="Alpha", value=1), Choice(label="Beta", value=2)]
    result = rank_choices("", choices)
    assert result == choices


def test_rank_choices_exact_beats_prefix():
    choices = [
        Choice(label="san", value=1),
        Choice(label="Santa", value=2),
        Choice(label="San Francisco", value=3),
    ]
    result = rank_choices("san", choices)
    assert result[0].value == 1


def test_rank_choices_alias_matches():
    choices = [Choice(label="United States", value="us", aliases=("usa", "america"))]
    result = rank_choices("usa", choices)
    assert len(result) == 1
    assert result[0].value == "us"


def test_normalize_text_lowercases_and_collapses():
    assert normalize_text("  Hello   World  ") == "hello world"
    assert normalize_text("UPPER") == "upper"


# ---------------------------------------------------------------------------
# core.py — uncovered branches
# ---------------------------------------------------------------------------


def test_say_lines_emits_all_lines():
    io = FakeIO([])
    context = InteractionContext(io=io)
    context.say_lines(["one", "two", "three"])
    assert io.outputs == ["one", "two", "three"]


def test_repeat_last_with_no_frame():
    io = FakeIO([])
    context = InteractionContext(io=io)
    result = context.repeat_last()
    assert result is False
    assert "Nothing to repeat." in io.outputs


def test_apply_common_command_help_uses_frame_help_text():
    io = FakeIO([])
    context = InteractionContext(io=io)
    context.last_frame = PromptFrame(prompt="Q?", help_text="Frame help here.")
    assert context.apply_common_command(Command("help")) is True
    assert "Frame help here." in io.outputs


def test_apply_common_command_help_no_text_at_all():
    io = FakeIO([])
    context = InteractionContext(io=io)
    assert context.apply_common_command(Command("help")) is True
    assert "No extra help for this step." in io.outputs


def test_apply_common_command_unknown_returns_false():
    io = FakeIO([])
    context = InteractionContext(io=io)
    assert context.apply_common_command(Command("unknowncmd")) is False


# ---------------------------------------------------------------------------
# io.py — basics
# ---------------------------------------------------------------------------


def test_null_text_io_accepts_writes():
    null = NullTextIO()
    assert null.writable() is True
    assert null.write("anything") == len("anything")


def test_prompt_handler_intercepts_read_prompt():
    with prompt_handler(lambda p, secret=False: f"handled:{p}"):
        result = read_prompt("Question: ")
    assert result == "handled:Question: "


def test_prompt_handler_restores_after_context():
    with prompt_handler(lambda p, secret=False: "test"):
        assert prompt_handler_var.get() is not None
    assert prompt_handler_var.get() is None


def test_prompt_handler_restores_after_exception():
    try:
        with prompt_handler(lambda p, secret=False: "x"):
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert prompt_handler_var.get() is None
