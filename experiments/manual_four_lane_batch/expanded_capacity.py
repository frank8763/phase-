"""Conservative two-filter storage accounting, independent of formal admission."""

from experiments.manual_four_lane.record_block_close import case_bound
from experiments.manual_four_lane_batch.batch_records import ENTRY, HEADER
from experiments.manual_four_lane_batch.depth_capacity import recorded_frame_bound
from experiments.manual_four_lane_batch.progress_records import storage_bound
from experiments.v2333_manual_four_cpu.budget import GLOBAL, MIB, ROOT_RESERVE, TRANSPORT
from experiments.v2334_four_lane_io.console import HOLD_BYTES


def readout(charged_before_group):
    if type(charged_before_group) is not int or charged_before_group < 0:
        raise ValueError('ACTUAL_CHARGED_BYTES_REQUIRED')
    # Keep the 16 GiB aggregate and its existing IO and root reserves. This
    # proposal reserves capacity only for the two explicitly requested filters.
    maximum = (GLOBAL-charged_before_group-TRANSPORT-ROOT_RESERVE)//2
    if maximum <= 0:
        raise ValueError('NO_RESERVED_SPACE_FOR_DUAL_FILTERS')
    lane = maximum//MIB*MIB
    holds = case_bound()
    other = sum(size for key, size in holds.items() if key != 'original_normal_pool')
    depth_payload = recorded_frame_bound(60000)['frame_bytes']
    # Each maximal fallback has its own member and block envelope here. The
    # logical name includes native tick and is an exact fixed-width filename.
    depth_per_frame = depth_payload+ENTRY.size+len('SCCR_DEPTH_000000.npz')+HEADER.size+32
    depth = 11520*depth_per_frame
    progress = storage_bound()
    latest_views = 2*(8192+4096)
    known = dict(non_normal=other, depth=depth, progress=progress,
                 progress_latest_views=latest_views, console=HOLD_BYTES)
    subtotal = sum(known.values())
    return dict(global_cap_bytes=GLOBAL, charged_before_group_bytes=charged_before_group,
                archive_reserve_bytes=TRANSPORT, root_reserve_bytes=ROOT_RESERVE,
                lane_limit_candidate_bytes=lane, lane_count=2,
                global_candidate_margin_bytes=GLOBAL-charged_before_group-TRANSPORT-ROOT_RESERVE-2*lane,
                conservative_known_reservations=known, known_reservation_subtotal_bytes=subtotal,
                remaining_for_query_json_prediction_and_setup_bytes=lane-subtotal,
                remaining_writers=['all query JSON and decision/audit records',
                                   'prediction recipes and their append framing',
                                   'initializer, internal caches and normal checkpoint files'],
                excludes_remaining_writers=True, production_quota_selected=False, formal_capacity_passed=False)
