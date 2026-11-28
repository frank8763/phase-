# 首TEB共同任务实际结果

分类：TECHNICAL_OR_UNQUALIFIED_EVIDENCE_CENSOR。原HCP point-goal适配/原配置未调，不冒完整ROSplugin。

{
  "closed": true,
  "common_method": "TEB",
  "common_task": "common_01",
  "classification": "TECHNICAL_OR_UNQUALIFIED_EVIDENCE_CENSOR",
  "qualified_whole_navigation_passed": false,
  "valid_finite_method_negative": false,
  "actual_native": 200,
  "own_replay_native": 200,
  "physical": {
    "actual_native": 200,
    "fully_recorded_native": 200,
    "minimum_actual_clearance_m": 0.31498918194116166,
    "minimum_self_margin_m": 0.009944851725426362,
    "bad_contacts": 0,
    "final_body": [
      -4.000063036520518,
      -1.9999544849496327,
      -7.23247111948151e-08,
      -1.0833237080721948e-05,
      -3.388483804457622e-09
    ],
    "final_translation_speed_m_s": 1.0838707181219234e-05,
    "root_guard_native_count": 200,
    "goal_distance_m": 8.000063036649994,
    "first_actor_detection": null,
    "actual_travel_after_detection_m": 0.0
  },
  "replay": {
    "replay_native": 200,
    "maximum_qpos_qvel_ctrl_mocap_error": 0.0,
    "contact_mismatched_ticks": 0,
    "passed": true
  },
  "independent_audit": {},
  "first_error": {
    "stage": "normal",
    "error": "AssertionError('BOUNDED_OUTPUT_PATH_ESCAPE')",
    "traceback": "Traceback (most recent call last):\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/driver.py\", line 88, in execute\n    result['navigation']=navigator.run(v,binding,task,source,out,save,quota,refresh)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/navigation.py\", line 58, in run\n    raw=client.query(wire,cycle);totals['query_returns']+=1\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/client.py\", line 46, in query\n    if self.process is None:self.start()\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/client.py\", line 23, in start\n    self.process=subprocess.Popen(argv,cwd=R,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,start_new_session=True)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1436_pathlib_control_rename/bounded_io.py\", line 72, in __init__\n    super().__init__(*args,**kwargs)\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/subprocess.py\", line 837, in __init__\n    errread, errwrite) = self._get_handles(stdin, stdout, stderr)\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/subprocess.py\", line 1619, in _get_handles\n    p2cread = self._get_devnull()\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/subprocess.py\", line 1082, in _get_devnull\n    self._devnull = os.open(os.devnull, os.O_RDWR)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1436_pathlib_control_rename/bounded_io.py\", line 62, in raw_open\n    if not boundary.busy and flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT|os.O_TRUNC|os.O_APPEND):boundary.charge(boundary.path(path),8192)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1436_pathlib_control_rename/bounded_io.py\", line 40, in path\n    assert p in self.control_paths or(p.is_relative_to(self.output)and p.parent.resolve().is_relative_to(self.output)),'BOUNDED_OUTPUT_PATH_ESCAPE'\nAssertionError: BOUNDED_OUTPUT_PATH_ESCAPE\n"
  },
  "secondary_errors": [
    {
      "stage": "ORIGINAL_COMPONENT_INDEPENDENT_AUDIT",
      "error": "FileNotFoundError(2, 'No such file or directory')",
      "traceback": "Traceback (most recent call last):\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/driver.py\", line 39, in attempt\n    try:return fn()\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/driver.py\", line 132, in <lambda>\n    result['independent_audit']=attempt('ORIGINAL_COMPONENT_INDEPENDENT_AUDIT',lambda:auditor.audit(task,audit_input,source))\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/audit_component.py\", line 33, in audit\n    answer=read(out/f'cycle_{cycle:04d}_teb_answer.json');returned+=1\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1834_teb_common_entry_gate/context.py\", line 7, in <lambda>\n    read=lambda p:json.loads(Path(p).read_text())\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/pathlib.py\", line 1134, in read_text\n    with self.open(mode='r', encoding=encoding, errors=errors) as f:\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1436_pathlib_control_rename/bounded_io.py\", line 92, in <lambda>\n    Path.open=lambda file,mode='r',*a,**kw:opener(original_path_open,file,mode,*a,**kw)\n  File \"/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/experiments/v1436_pathlib_control_rename/bounded_io.py\", line 54, in opener\n    if boundary.busy or not writable:return original(file,mode,*args,**kwargs)\n  File \"/home/linghu/miniconda3/envs/mk_mujoco/lib/python3.10/pathlib.py\", line 1119, in open\n    return self._accessor.open(self, mode, buffering, encoding, errors,\nFileNotFoundError: [Errno 2] No such file or directory: '/home/linghu/Documents/Codex/2026-10-31/new-chat/phase-/runs/v1834_teb_common_entry_gate/actual/cycle_0000_teb_answer.json'\n"
    }
  ],
  "outer_first_error": null,
  "canonical_initializations": 1,
  "internal_factory_count": null,
  "full_modelwork_total": null,
  "source_members": 14625,
  "source_all_SHA_verified_after_exit": true,
  "no_global_algorithm_failure_or_superiority_claim": true,
  "scientific_denominator_retained": true,
  "remote_pending": true
}

原全部20消融与历史G4C/Final300另账；此case不能单独说明相对RPCCR收益或统计优势。
