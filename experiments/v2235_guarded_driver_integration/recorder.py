"""All-step exception diagnostics; writer receipts cannot unpoison native."""
import copy
from experiments.v2231_all_exception_capture.observer import AllExceptionCapture,snapshot,exception_chain
from experiments.v2235_guarded_driver_integration.contact_binding import FrozenContactBuffers as ContactBuffers,matches_original_frame

class ContactExceptionCapture(AllExceptionCapture):
    def __init__(self,vehicle,**kwargs):
        self.buffers=ContactBuffers(vehicle)
        super().__init__(vehicle,**kwargs)

    def native(self,*args,**kwargs):
        record=self.active
        assert record is not None and record['native_status']=='NOT_CALLED'
        record['raw_contact_before']=self.buffers.read('before_original_native_call')
        record['native_status']='INFLIGHT_UNKNOWN';self.poisoned=True
        answer=self.original_native(*args,**kwargs)
        record['native_status']='RETURNED';self.returned+=1
        record['immediate_native_state']=snapshot(self.vehicle.d)
        record['raw_contact_immediate']=self.buffers.read('immediately_after_original_native_return_before_actor_sync')
        self.poisoned=False
        return answer

    def _save_failure(self,record,primary):
        # A step exception is a physical/source/evidence anomaly: sticky stop.
        # An outer navigator refusal does NOT call this method and still uses
        # the original200errorstop path. Never shorten that normal closure.
        self.poisoned=True;v=self.vehicle
        assert len(self.failure_receipts)<2
        record['after_state']=snapshot(v.d)
        record['count_after']=v.count;record['canonical_rows_after']=len(v.rows)
        record['raw_contact_final']=self.buffers.read('after_original_step_exception_as_exposed_cache')
        record['contacts_appended']=copy.deepcopy(v.contacts[record['contacts_before']:])
        record['original_exception_chain']=exception_chain(primary)
        record['catalog_snapshot']=self.buffers.catalog
        record['catalog_sha256']=self.buffers.catalog_sha256
        record['final_buffer_matches_original_check_appended_frame']=matches_original_frame(record['raw_contact_final'],record['contacts_appended'])
        record['canonical_row_appended']=len(v.rows)==record['canonical_rows_before']+1
        record['canonical_missing_row_not_fabricated']=True
        record['count_consistent_with_known_return']=(v.count==record['count_before']+1 if record['native_status']=='RETURNED'else(v.count==record['count_before']if record['native_status']=='NOT_CALLED'else None))
        record['sticky_native_block_after_step_exception']=True
        receipt=self.write(record)
        assert type(receipt)is dict and receipt.get('complete_available_diagnostics')is True
        self.failure_receipts.append(copy.deepcopy(receipt))
        if record['phase']=='normal':self.failed_normal=True
        # Deliberately no unpoison, even for a forged complete callback flag.
