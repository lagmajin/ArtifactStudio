#pragma once
#include <cstdint>

namespace iae::temporal {
struct Key {
    unsigned width,height,revision,warp,cut;
    bool operator==(const Key&) const = default;
};
struct History {
    Key key{};
    unsigned last=0;
    bool valid=false;
    bool hit(Key request,unsigned t) const {
        return valid && request==key && t>last && t-last==1 && t>=request.cut;
    }
    void commit(Key request,unsigned t) {
        key=request;
        last=t;
        valid=true;
    }
};
struct Basis {
    unsigned width=0,height=0,revision=0;
    bool hit(Key k) const {
        return k.warp==0 && k.width==width && k.height==height && k.revision==revision;
    }
    void commit(Key k) {
        width=k.width;
        height=k.height;
        revision=k.revision;
    }
};
}
