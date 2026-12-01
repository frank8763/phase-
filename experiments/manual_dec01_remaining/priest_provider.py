"""Adapted PRIEST provider for the unchanged Phase vehicle supervisor."""

from experiments.manual_dec01_remaining import priest_departure, priest_online
from experiments.manual_four_lane.providers import Filter, shared_frame
from experiments.v2271_joined_initializer_recording_driver.metadata_pack import serialized

import json


class Priest(Filter):
    def __init__(self, *, port, **kwargs):
        super().__init__(method='PRIEST', **kwargs)
        self.port = port

    def propose(self, receipt, selected, *, causal, query):
        if query != self.queries or self.pending is not None or self.capture_shared is None:
            raise ValueError('PRIEST_PROVIDER_QUERY_OR_SENSOR_LIFETIME')
        frame = self.build_request(self.np, receipt, None, selected, self.source,
                                   run_id=self.run_id, causal=causal)
        frame = shared_frame(frame, receipt, self.capture_shared(receipt), self.np, self.source)
        # Use the same field order the lossless wire reader restores from INPUT.
        try:
            message = priest_online.request(frame,selected,self.port,self.source,sequence=query)
        except ValueError as error:
            if (priest_departure.ORIGIN_REFUSAL_AUTHORIZATIONS.intersection(self.source)
                    and str(error) == 'PRIEST_CURRENT_ORIGIN_DOMAIN'):
                self.save(f'FILTER_QUERY_{query:04d}_ORIGIN_REFUSAL.json',
                          dict(sequence=query,frame=frame,error=str(error),sent_to_peer=False))
            raise
        message = json.loads(serialized(message))
        self.save(f'FILTER_QUERY_{query:04d}_INPUT.json', message)
        if self.client is None:
            self.client = self.client_factory(self.save, message)
            answer = self.client.query()
        else:
            answer = self.client.query(message)
        self.pending = priest_online.proposal(message, answer['reply'],
                                             identity=priest_online.projection_identity(self.source))
        self.queries += 1
        return self.pending

    def summary(self):
        return dict(method=self.method, adapted_author_identity=priest_online.projection_identity(self.source),
                    native_optimizer_queries=self.queries, physical_authority=False)
