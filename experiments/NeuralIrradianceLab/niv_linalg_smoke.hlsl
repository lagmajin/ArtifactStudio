#include <dx/linalg.h>

ByteAddressBuffer Parameters : register(t0);
RWStructuredBuffer<float> Results : register(u0);

[numthreads(1, 1, 1)]
void main(uint3 dispatchThreadId : SV_DispatchThreadID)
{
    using MatrixType = dx::linalg::Matrix<
        dx::linalg::ComponentType::F32,
        4,
        4,
        dx::linalg::MatrixUse::A,
        dx::linalg::MatrixScope::Thread>;

    MatrixType matrix = MatrixType::Load<dx::linalg::MatrixLayout::RowMajor>(
        Parameters,
        0,
        16);

    vector<float, 4> input = {1.0, 2.0, 3.0, 4.0};
    vector<float, 4> bias = {0.25, 0.5, 0.75, 1.0};
    vector<float, 4> output = dx::linalg::MultiplyAdd<float>(matrix, input, bias);
    Results[dispatchThreadId.x] = output[0];
}
