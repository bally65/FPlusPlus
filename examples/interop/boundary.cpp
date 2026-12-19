// C++ exceptions must be handled inside a noexcept bridge.
#include <stdexcept>
#include <cstdint>
extern "C" std::int32_t cpp_status(std::int32_t argument) noexcept {
    try {
        if (argument < 0) throw std::domain_error("negative");
        return argument;
    } catch (const std::domain_error&) {
        return -1;
    } catch (...) {
        return -2;
    }
}
