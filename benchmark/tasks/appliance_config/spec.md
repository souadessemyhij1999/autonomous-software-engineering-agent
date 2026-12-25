# Appliance configuration check

Appliance configurations are stored as JSON. Check one configuration and
return every problem as a short error code.

## Interface

```python
def check_config(text) -> list[str]: ...
```

## Requirements

- **R1** If `text` is not valid JSON, return `["invalid_json"]`. If it is valid JSON but not an object, return `["not_object"]`.
- **R2** The keys `device`, `program`, `max_temp_c` and `child_lock` are required. Each missing key gives `"missing:<key>"`; any other key gives `"unknown_key:<key>"`.
- **R3** Types: `device` and `program` are strings, `max_temp_c` is an integer (a boolean or float is not), `child_lock` is a boolean. A present key with the wrong type gives `"type:<key>"`.
- **R4** `device` must be `"oven"` or `"dishwasher"`, otherwise `"unknown_device"`. The range and programme checks in R5 only run when the device is known.
- **R5** For an oven, `max_temp_c` must be between 50 and 275 inclusive and `program` one of `bake`, `grill`, `fan`. For a dishwasher, `max_temp_c` must be between 40 and 75 inclusive and `program` one of `eco`, `intensive`, `quick`. Violations give `"range:max_temp_c"` and `"program_not_supported"`. Skip a check when its field is missing or has the wrong type.
- **R6** Return the codes sorted alphabetically; a valid configuration returns `[]`.
- **R7** A non-string argument raises `TypeError`.

## Examples

| call | result |
|---|---|
| `check_config('{"device": "oven", "program": "bake", "max_temp_c": 200, "child_lock": false}')` | `[]` |
| `check_config('[1, 2]')` | `["not_object"]` |
| `check_config('{"device": "oven", "program": "eco", "max_temp_c": 300, "child_lock": true}')` | `["program_not_supported", "range:max_temp_c"]` |
