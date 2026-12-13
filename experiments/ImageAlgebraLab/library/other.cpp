#include <iae/ImageAlgebra.hpp>

bool other(const iae::FrameRequest& request, const iae::Profiles& costs, iae::FramePlan& out){
    return iae::planFrame(request,costs,out);
}
