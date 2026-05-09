#include <array>
#include <map>
#include <string>

struct CalibrationProfile {
    std::string model_name;
    double emissivity;
    double focal_length_mm;
    std::map<std::string, double> coefficients;
    std::array<std::array<double, 3>, 3> fov_correction_matrix;
    std::string calibration_json;
};

std::map<std::string, CalibrationProfile> BuildCalibrationRegistry() {
    std::map<std::string, CalibrationProfile> registry;

// <AUTO_CALIBRATION_BEGIN>
    // Agent will insert/update camera-specific calibration profiles here.
// <AUTO_CALIBRATION_END>

    return registry;
}
