#pragma once

#include "InferencePipeline.hpp"

#include "neuriplo/tasks/core/vision/image.hpp"

#include <cstdint>
#include <vector>

class CLICommand {
public:
  virtual ~CLICommand() = default;
  virtual int execute(InferencePipeline &pipeline) = 0;
};

// encoded_source: the source's original file bytes in encoded-image mode, so
// warmup and benchmark send the same payload as the real request. Empty for
// every other mode, where the decoded image is what gets sent. The one-argument
// constructors are kept as separate overloads, not a default argument, so the
// existing constructor symbols stay available.
class WarmupCommand : public CLICommand {
public:
  explicit WarmupCommand(neuriplo_tasks::vision::Image image);
  WarmupCommand(neuriplo_tasks::vision::Image image,
                std::vector<uint8_t> encoded_source);
  int execute(InferencePipeline &pipeline) override;

private:
  neuriplo_tasks::vision::Image image_;
  std::vector<uint8_t> encoded_source_;
};

class BenchmarkCommand : public CLICommand {
public:
  explicit BenchmarkCommand(neuriplo_tasks::vision::Image image);
  BenchmarkCommand(neuriplo_tasks::vision::Image image,
                   std::vector<uint8_t> encoded_source);
  int execute(InferencePipeline &pipeline) override;

private:
  neuriplo_tasks::vision::Image image_;
  std::vector<uint8_t> encoded_source_;
};

class RunInferenceCommand : public CLICommand {
public:
  int execute(InferencePipeline &pipeline) override;
};

class ExportMetadataCommand : public CLICommand {
public:
  int execute(InferencePipeline &pipeline) override;
};

// Shared single-frame inference path used by the CLI and Python binding.
std::vector<neuriplo_tasks::Result>
inferFrame(InferencePipeline &pipeline,
           const neuriplo_tasks::vision::Image &frame,
           const std::vector<uint8_t> *encoded_source = nullptr);

// Loads a still image in the app's packed BGR UInt8 representation.
neuriplo_tasks::vision::Image loadBgrImage(const std::string &path);
