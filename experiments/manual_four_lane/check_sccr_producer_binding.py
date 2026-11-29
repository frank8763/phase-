"""Actual source-path/AST check, no saved-case or sensor/model execution."""
import ast
import hashlib
import json
import os
from pathlib import Path

from experiments.manual_four_lane.sccr_source import bodies,PARENT,R


def main():
    if os.sched_getaffinity(0)!={0}:raise ValueError('SOURCE_BINDING_CHECK_CPU0')
    path=PARENT/'private_snapshot.py'
    original=path.read_bytes();changed=bodies()[path.name]
    old=ast.parse(original);new=ast.parse(changed)
    count=0
    # Restore only the two producer-file identity expressions. Whole-module
    # equality proves the live state reads and geometric formulas unchanged.
    class Restore(ast.NodeTransformer):
        def visit_Call(self,node):
            nonlocal count
            if ast.unparse(node)=='Path(__file__).absolute()':
                count+=1
                return ast.copy_location(ast.parse("C/'private_snapshot.py'",mode='eval').body,node)
            return self.generic_visit(node)
    restored=Restore().visit(new)
    assert count==2 and ast.dump(restored,include_attributes=False)==ast.dump(old,include_attributes=False)
    common_C=R/'experiments/v2271_joined_initializer_recording_driver'
    assert not (common_C/'private_snapshot.py').exists()
    assert path.is_file()and not path.is_symlink()
    # A same-named file in a foreign directory must not select the SCCR body.
    from experiments.manual_four_lane.production_source import bodies as production
    selected=production('SCCR')
    assert selected[path]==changed
    assert common_C/'private_snapshot.py'not in selected
    print(json.dumps(dict(scope='SCCR_PRODUCER_IDENTITY_SOURCE_REPAIR_ONLY',
        actual_source=str(path.relative_to(R)),old_common_C_target_exists=False,
        correct_absolute_body_selected=True,foreign_same_basename_not_selected=True,
        whole_module_AST_erasure_exact=True,changed_pin_sites=2,
        original_sha256=hashlib.sha256(original).hexdigest(),derived_sha256=hashlib.sha256(changed).hexdigest(),
        source_admission_thresholds_unchanged=True,source_qualification_created=False,
        actor_sensor_model_native_replay_scientific_audit=0,algorithm_starts=0,formal48=0),sort_keys=True))


if __name__=='__main__':main()
