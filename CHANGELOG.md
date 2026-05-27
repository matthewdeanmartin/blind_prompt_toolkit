# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

## [Unreleased]

### Added

- Initial project scaffolding
- Core component model (`Component`, `InteractionContext`)
- Adapters (`BlindIO`, `ConsoleIO`)
- Input widgets: `FreeTextInput`, `LargeTextInput`, `ChoiceInput`, `EnumInput`,
  `MultiSelectInput`, `IntegerInput`, `DecimalInput`, `NumberRangeInput`, `YesNoInput`
- Temporal inputs: `DateInput`, `TimeInput`, `DateTimeInput`, `DateRangeInput`, `DurationInput`
- Display widgets: `TextDisplay`, `ListViewer`, `KeyValueViewer`, `TableViewer`,
  `LongTextReader`, `SearchResultsViewer`
- Tree/file navigation: `TreeNavigator`, `FilePicker`
- Form primitives: `SequentialForm`, `NonlinearForm`, `Wizard`
- Command parsing: `Command`, `parse_command`
- Verbosity control: `Verbosity`, `VerbosityController`
- Exception hierarchy: `BlindPromptError`, `InteractionCancelled`, `StepBack`, `StepSkip`
