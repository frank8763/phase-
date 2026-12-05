// Frozen V1044 response and geometry with the V856 plant allocator.
#include "../v2296_rpccr_pose_goal/rpccr_search_v1.cpp"

extern "C" int production_certificate(
    const double *initial, const double *last, double integral,
    const double *limits, const double *rates, const double *p,
    const double *rectangles, int nr, const double *circles, int nc,
    double requested_v, double requested_w, double *result, double *trace) {
    const Geometry geometry{rectangles, circles, nullptr, nr, nc, 0, 0., 0.};
    constexpr int committed = 5, stop = 2200;
    const double maxk = std::tan(.42722137342572125) / .6;
    double s[8], u[4];
    std::copy(initial, initial + 8, s);
    std::copy(last, last + 4, u);
    result[0] = geometry.static_value(s[0], s[1], s[2]);
    result[1] = 1e100;
    result[2] = 1.;
    for (int i = 0; i < committed + stop; ++i) {
        const double v = i < committed ? requested_v : 0.;
        const double w = i < committed ? clip(requested_w, -std::abs(v)*maxk, std::abs(v)*maxk) : 0.;
        double desired[4] = {u[0], u[1], 0., 0.};
        if (std::abs(v) < .005) {
            integral = 0.;
        } else {
            const double error = v - s[3];
            integral = clip(integral + error*.01, -.4, .4);
            const double mean = clip(v/.12 + 8.*error + 4.*integral, -6., 6.);
            const double yaw = clip(w + 1.5*(w - s[5]), -std::abs(v)*maxk, std::abs(v)*maxk);
            const double angle = std::atan(.6*yaw/v);
            if (std::abs(angle) < 1e-10) {
                desired[0] = desired[1] = 0.;
            } else {
                const double radius = .6/std::tan(std::abs(angle));
                const double inner = std::atan(.6/(radius-.27));
                const double outer = std::atan(.6/(radius+.27));
                desired[0] = angle > 0. ? inner : -outer;
                desired[1] = angle > 0. ? outer : -inner;
            }
            const double difference = yaw*.54/(2.*.12);
            desired[2] = mean - difference;
            desired[3] = mean + difference;
        }
        for (int j = 0; j < 4; ++j) {
            const double increment = (rates[j]*.08)*.01/.08;
            const double next = clip(clip(desired[j], limits[2*j], limits[2*j+1]),
                                     u[j]-increment, u[j]+increment);
            if (!std::isfinite(next) || next < limits[2*j]-1e-10 ||
                next > limits[2*j+1]+1e-10 || std::abs(next-u[j]) > increment+1e-10) return 1;
            u[j] = next;
        }
        const double steer_rate = p[2]*s[7] + p[3]*(virt(u)-s[6]);
        const double steer = s[6] + .01*steer_rate;
        const double mean = (u[2]+u[3])/2.;
        double speed = p[4]*s[3] + p[5]*mean;
        if (std::abs(v-.08) <= 1e-12) {
            const double curvature = std::tan(steer)/.6;
            speed += p[8]*mean*curvature*curvature;
        }
        const double middle_speed = (s[3]+speed)/2.;
        const double middle_steer = (s[6]+steer)/2.;
        const double dyaw = p[0]*middle_speed*std::tan(middle_steer)/.6*.01 + p[1]*(steer-s[6]);
        const double yaw_speed = p[0]*speed*std::tan(steer)/.6 + p[1]*steer_rate;
        const double lateral = p[6]*speed*std::tan(steer)/.6 + p[7]*steer_rate;
        const double middle_lateral = (s[4]+lateral)/2.;
        const double yaw = s[2] + dyaw/2.;
        s[0] += .01*(middle_speed*std::cos(yaw) - middle_lateral*std::sin(yaw));
        s[1] += .01*(middle_speed*std::sin(yaw) + middle_lateral*std::cos(yaw));
        s[2] += dyaw;
        s[3] = speed;
        s[4] = lateral;
        s[5] = yaw_speed;
        s[6] = steer;
        s[7] = steer_rate;
        if (!std::all_of(s, s+8, [](double x){ return std::isfinite(x); })) return 2;
        const double clearance = geometry.static_value(s[0], s[1], s[2]);
        const int slot = i < committed ? 0 : 1;
        result[slot] = std::min(result[slot], clearance);
        if (std::abs(speed) > .13 || std::abs(lateral) > .03 || std::abs(yaw_speed) > .16 ||
            (i >= committed+stop-50 && (std::hypot(speed,lateral)>.03 || std::abs(yaw_speed)>.03 ||
                                                     std::abs(steer_rate)>.03))) result[2] = 0.;
        if (trace != nullptr) {
            std::copy(s, s+8, trace+(12*i));
            std::copy(u, u+4, trace+(12*i)+8);
        }
    }
    return 0;
}
