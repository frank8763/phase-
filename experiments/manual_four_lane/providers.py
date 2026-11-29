"""Actual method adapters; production assembly must pin every loaded source.

No default proposal, substitute controller, clipping or guessed recurrence.
An unsupported transition refuses before it changes physical/controller state.
"""
class StatelessTransitions:
    def route(self, receipt, path, segments, *, plan_id):
        pass

    def before_segment_stop(self, receipt):
        pass

    def after_segment_stop(self, receipt, *, origin_native, native):
        assert native == 2200 and receipt['packet']['native_tick'] == origin_native+native

    def commit(self, receipt, proposal, applied_rows):
        assert len(applied_rows) == 5


class Filter(StatelessTransitions):
    """One persistent original PSF or PCBF solver, full fresh route frames."""
    def __init__(self, *, method, task, source, np, save, build_request, client_factory):
        if method not in ('PSF', 'PCBF'):
            raise ValueError('EXACT_FILTER_METHOD_REQUIRED')
        self.method, self.run_id = method, task['run_id']
        self.task, self.source, self.np, self.save = task, source, np, save
        self.build_request, self.client_factory = build_request, client_factory
        self.client = None
        self.queries = 0

    def propose(self, receipt, selected, *, causal, query):
        if query != self.queries:
            raise ValueError('FILTER_QUERY_SEQUENCE')
        frame = self.build_request(self.np, receipt, None, selected, self.source,
                                   run_id=self.run_id, causal=causal)
        if frame['current']['method'] != self.method:
            raise ValueError('FILTER_METHOD_CROSSED_LANES')
        self.save(f'FILTER_QUERY_{query:04d}_INPUT.json', frame)
        if self.client is None:
            self.client = self.client_factory(self.save, frame)
            answer = self.client.query()
        else:
            answer = self.client.query(frame)
        self.queries += 1
        return answer['proposal']

    def close(self):
        if self.client is not None:
            self.client.close()

    def summary(self):
        return dict(method=self.method, native_optimizer_queries=self.queries,
                    nominal='ORIGINAL_SHARED_PUBLIC_ROUTE_PP', output_projection='STRICT_UNCHANGED',
                    role='IDEAL_KINEMATIC_FILTER_UNDER_ORIGINAL_PHYSICAL_SUPERVISOR')


class SCCR:
    """Persistent learned policy; all history comes from committed actual rows.

The current inherited controller has no transition for a supervisor-only
2200-step intermediate stop or a changed public path. Those transitions are
explicitly refused, rather than resetting its memory to obtain a run.
"""
    method = 'SCCR'

    def __init__(self, *, task, controller, sampler, save, np):
        self.run_id, self.controller, self.sampler = task['run_id'], controller, sampler
        self.save, self.np = save, np
        self.queries = self.commits = 0
        self.closed = False

    def route(self, receipt, path, segments, *, plan_id):
        if plan_id != 0:
            raise ValueError('SCCR_UNQUALIFIED_PERSISTENT_ROUTE_TRANSITION')
        if len(segments) != 1:
            raise ValueError('SCCR_MULTI_SEGMENT_STOP_TRANSITION_UNQUALIFIED')
        np = self.np
        body = path[:, :2]+.3*np.column_stack([np.cos(path[:, 2]), np.sin(path[:, 2])])
        if not np.array_equal(body.astype(np.float32), np.asarray(self.sampler.path, np.float32)):
            raise ValueError('SCCR_SHARED_PUBLIC_FRONTEND_MISMATCH')

    def propose(self, receipt, selected, *, causal, query):
        if query != self.queries or self.closed:
            raise ValueError('SCCR_QUERY_SEQUENCE_OR_CLOSED')
        record = self.sampler.capture(receipt)
        proposal = self.controller.propose(record, episode_id=self.run_id)
        self.save(f'SCCR_CP_{receipt["packet"]["native_tick"]:06d}_PROPOSAL.json', proposal)
        self.queries += 1
        return dict(proposal, raw_request=proposal['request'], actual_execution_permitted=False)

    def commit(self, receipt, proposal, applied_rows):
        committed = self.controller.commit(receipt['packet'], episode_id=self.run_id,
                                           token=proposal['token'], applied_rows=applied_rows)
        self.save(f'SCCR_CP_COMMIT_{receipt["packet"]["native_tick"]:06d}.json', committed)
        self.commits += 1

    def before_segment_stop(self, receipt):
        raise ValueError('SCCR_SUPERVISOR_STOP_MEMORY_TRANSITION_UNQUALIFIED')

    def after_segment_stop(self, *args, **kwargs):
        raise ValueError('SCCR_STOP_TRANSITION_MUST_REFUSE_BEFORE_PHYSICS')

    def close(self):
        if self.closed:
            return
        self.closed = True
        try:
            self.controller.close()
        finally:
            self.sampler.close()

    def summary(self):
        return dict(method=self.method, controller_identity='SCCR_CP_SHARED_ROUTE_V1',
                    learned_queries=self.queries, actual_prefix_commits=self.commits,
                    original_environment_equivalent=False, projected_command_adapter=True,
                    route_transition_qualified=False, intermediate_stop_transition_qualified=False)


# PRIEST is deliberately not registered here: no applicable orientation-coupled
# author solver is implemented. A string/boolean or the old translation-only
# solver must not be sufficient to manufacture a fourth runnable provider.
