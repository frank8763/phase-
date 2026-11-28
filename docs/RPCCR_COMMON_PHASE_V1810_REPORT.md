# 首RPCCR共同任务实际结果

分类：VALID_FINITE_METHOD_REFUSAL_WITH_INDEPENDENT_PREFIX_AUDIT。原RPCCR full/config未调参，与DWA common01原物理任务完全一致。

{
  "closed": true,
  "common_method": "RP-CCR",
  "common_task": "common_01",
  "classification": "VALID_FINITE_METHOD_REFUSAL_WITH_INDEPENDENT_PREFIX_AUDIT",
  "qualified_whole_navigation_passed": false,
  "valid_finite_method_negative": true,
  "actual_native": 36610,
  "own_replay_native": 36610,
  "physical": {
    "actual_native": 36610,
    "fully_recorded_native": 36610,
    "minimum_actual_clearance_m": 0.27698465551487667,
    "minimum_self_margin_m": 0.009159481359201027,
    "bad_contacts": 0,
    "final_body": [
      1.1751332805182202,
      -0.889150129478084,
      -0.4451185953016145,
      6.921073646752288e-07,
      -3.364575245605226e-06
    ],
    "final_translation_speed_m_s": 6.970371373768964e-07,
    "root_guard_native_count": 36610,
    "goal_distance_m": 3.0354339751795476,
    "first_actor_detection": {
      "native_tick": 15010,
      "sim_time": 150.10000000000846,
      "xy": [
        0.11328550796960601,
        -0.5507930038046998
      ],
      "rays": [
        28
      ],
      "source": "actual physical sensor return and corrupted range; offline-only actor attribution"
    },
    "actual_travel_after_detection_m": 2.016090296576983
  },
  "replay": {
    "replay_native": 36610,
    "maximum_qpos_qvel_ctrl_mocap_error": 0.0,
    "contact_mismatched_ticks": 0,
    "passed": true
  },
  "independent_audit": {
    "passed": true,
    "actual_replay_verified": true,
    "qualification_only": false,
    "safety_evidence_only": true,
    "functional_passed": false,
    "native_reviewed": 36610,
    "control_error": 2.220446049250313e-16,
    "memory_error": 2.220446049250313e-16,
    "all_actual_clearance_m": 0.27698465551487667,
    "analytical_cpp_native": 0,
    "models": 0,
    "new_mujoco_native": 0,
    "not_whole_goal_pass": true,
    "canonical_first_error_preserved": true,
    "original_numeric_actual_prefix_gates_unchanged": true,
    "prefix_import_dependency": {
      "path": "experiments/v1195_eight_gib_timed_refuge/route_tools.py",
      "sha256": "e872fa8a7303399f919abe64e814383f3972aa9fd3e08d1eaf62a673c8416af3",
      "original_parent_import_directory": true
    }
  },
  "first_error": {
    "stage": "normal",
    "error": "AssertionError('NO_CURRENT_WHOLE_GOAL_SOURCE')",
    "traceback": "Traceback (most recent call last):\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1810_rpccr_common_phase/driver.py\", line 92, in execute\n    binding['owner'].navigate(v,read(out/'physics/SETUP.json'),task,window['normal_end_unix'],out,result)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1281_partial_reconnection_fixed24/owner.py\", line 65, in navigate\n    result['recovery_origin_native']=v.count;result['feedback_execution']=execute(v,setup,seed,end,evidence,out,causal.packet);goal=float(np.linalg.norm(np.asarray(v.body()[:2])-task['goal_xy']));assert goal<=.45 and np.linalg.norm(v.body()[3:])<=.03,'FRESH_ORIGINAL_GOAL_AND_STOP';assert np.linalg.norm(np.asarray(v.body()[:2])-evidence.first['xy'])>=1.,'FRESH_ONE_METRE_AFTER_DISCOVERY';result.update(passed=True,status='FRESH_T0_GOAL_AND_STOP',actual_original_goal_reached=True,actual_goal_distance_m=goal,static_renewals=static_renewals)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1810_rpccr_common_phase/runtime_binding.py\", line 60, in <lambda>\n    owner.execute=lambda *args:dispatch.execute(*args,output=output,remaining_fn=lambda:remaining(window))\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1281_partial_reconnection_fixed24/route_dispatch.py\", line 83, in execute\n    return current_executor().execute(v, setup, original, end, evidence, out, packet_fn,\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1281_partial_reconnection_fixed24/live_entry.py\", line 81, in execute\n    answer=goal_entry.execute(v,setup,fresh,gt,time.monotonic()+max(0.,end-time.time()-120),\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1218_fixed24_current/goal_package/goal_entry.py\", line 97, in execute\n    assert plan['passed'],'NO_CURRENT_WHOLE_GOAL_SOURCE'\nAssertionError: NO_CURRENT_WHOLE_GOAL_SOURCE\n"
  },
  "secondary_errors": [],
  "outer_first_error": null,
  "canonical_initializations": 1,
  "internal_factory_count": null,
  "full_modelwork_total": null,
  "source_members": 14435,
  "source_all_SHA_verified_after_exit": true,
  "no_global_algorithm_failure_or_superiority_claim": true,
  "scientific_denominator_retained": true,
  "remote_pending": true
}

原全部20消融与历史G4C/Final300另账；此case不能单独说明相对RPCCR收益或统计优势。
