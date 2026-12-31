#include "CLICommands.hpp"
#include "InferenceBackendSetup.hpp"
#include "TaskRouting.hpp"
#include "neuriplo/tasks/core/result_types.hpp"
#include "neuriplo/tasks/core/vision/stb_io.hpp"

#include <glog/logging.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <algorithm>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

namespace py = pybind11;
using namespace py::literals;
using neuriplo_tasks::Result;
using neuriplo_tasks::vision::Image;

namespace {

void initializeLogging() {
  static std::once_flag initialized;
  std::call_once(initialized, [] {
    if (!google::IsGoogleLoggingInitialized()) {
      google::InitGoogleLogging("neuriplo-infer-python");
    }
  });
}

template <typename DetectionLike>
void addBox(py::dict &value, const DetectionLike &result) {
  value["class_id"] = result.class_id;
  value["class_confidence"] = result.class_confidence;
  value["bbox"] =
      py::dict("x"_a = result.bbox.x, "y"_a = result.bbox.y,
               "width"_a = result.bbox.width, "height"_a = result.bbox.height);
}

py::dict resultToDict(const Result &result) {
  py::dict value;
  std::visit(
      [&value](const auto &item) {
        using T = std::decay_t<decltype(item)>;
        value["kind"] = "Unknown";
        if constexpr (std::is_same_v<T, neuriplo_tasks::Classification>) {
          value["kind"] = "Classification";
          value["class_id"] = item.class_id;
          value["class_confidence"] = item.class_confidence;
        } else if constexpr (std::is_same_v<T, neuriplo_tasks::Detection>) {
          value["kind"] = "Detection";
          addBox(value, item);
        } else {
          throw std::runtime_error(
              "Python Runner does not support result type");
        }
      },
      result);
  return value;
}

class Runner {
public:
  Runner(std::string model, std::string model_type, std::string backend,
         std::string labels)
      : model_(std::move(model)), model_type_(std::move(model_type)),
        backend_(std::move(backend)) {
#ifdef NEURIPLO_INFER_LOCAL_BACKEND
    if (backend_.empty()) {
      backend_ = NEURIPLO_INFER_LOCAL_BACKEND;
    }
#endif
    if (model_.empty()) {
      throw std::invalid_argument("model path must not be empty");
    }
    if (model_type_.empty()) {
      throw std::invalid_argument("model_type must not be empty");
    }
    const auto task_type = getTaskTypeForModel(model_type_);
    if (task_type != neuriplo_tasks::TaskType::Classification &&
        task_type != neuriplo_tasks::TaskType::Detection) {
      throw std::invalid_argument(
          "Python Runner currently supports classification and detection");
    }
    initializeLogging();

    if (!backend_.empty()) {
      const auto available = available_backend_ids();
      if (std::find(available.begin(), available.end(), backend_) ==
          available.end()) {
        std::ostringstream message;
        message << "backend '" << backend_ << "' is unavailable in this build";
        if (!available.empty()) {
          message << ". Available backends: ";
          for (std::size_t i = 0; i < available.size(); ++i) {
            if (i != 0) {
              message << ", ";
            }
            message << available[i];
          }
        }
        throw std::invalid_argument(message.str());
      }
    }

    AppConfig config;
    config.weights = model_;
    config.detectorType = model_type_;
    config.labelsPath = std::move(labels);
    config.use_gpu = false;
    InferencePipelineBuilder::LocalEngineFactory engine_factory =
        [selected_backend = backend_](
            const std::string &weights, bool use_gpu, size_t batch_size,
            const std::vector<std::vector<int64_t>> &input_sizes) {
          EngineOptions options;
          options.model_path = weights;
          options.backend_id = selected_backend;
          options.use_gpu = use_gpu;
          options.batch_size = batch_size;
          options.input_sizes = input_sizes;
          return setup_inference_engine(options);
        };
    pipeline_ = std::make_unique<InferencePipeline>(
        InferencePipelineBuilder(config, std::move(engine_factory)).build());
  }

  py::list predict(const std::string &image_path) {
    std::lock_guard<std::mutex> lock(mutex_);
    const Image image = loadBgrImage(image_path);
    const auto results = inferFrame(*pipeline_, image);
    py::list converted;
    for (const auto &result : results) {
      converted.append(resultToDict(result));
    }
    return converted;
  }

  const std::string &backend() const noexcept { return backend_; }

private:
  std::string model_;
  std::string model_type_;
  std::string backend_;
  std::unique_ptr<InferencePipeline> pipeline_;
  std::mutex mutex_;
};

} // namespace

PYBIND11_MODULE(_native, module) {
  module.doc() = "Native neuriplo-infer pipeline bindings";
  module.def("available_backends", [] { return available_backend_ids(); });
  py::class_<Runner>(module, "Runner")
      .def(py::init<std::string, std::string, std::string, std::string>(),
           py::arg("model"), py::arg("model_type"), py::arg("backend") = "",
           py::arg("labels") = "")
      .def("predict", &Runner::predict, py::arg("image"))
      .def_property_readonly("backend", &Runner::backend);
}
