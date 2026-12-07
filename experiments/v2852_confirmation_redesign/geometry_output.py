"""Run the frozen geometry screen with JSON-native NumPy scalars."""

import json

import numpy as np

from build import write_json
import geometry


def json_scalar(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"Unsupported geometry output value: {type(value).__name__}")


def write_geometry(path, value):
    # Convert only the serialized output. The frozen calculation and
    # eligibility comparisons complete before this function is called.
    encoded = json.dumps(value, default=json_scalar, allow_nan=False)
    write_json(path, json.loads(encoded))


if __name__ == "__main__":
    geometry.write_json = write_geometry
    geometry.main()
