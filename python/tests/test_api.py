import unittest
import os
import json

from neuriplo_infer import Runner, available_backends


class RunnerContractTests(unittest.TestCase):
    def test_lists_available_backends(self):
        self.assertIsInstance(available_backends(), list)

    def test_requires_model_path(self):
        with self.assertRaisesRegex(ValueError, "model path"):
            Runner("", "yolov10")

    def test_rejects_specialized_task_route(self):
        with self.assertRaisesRegex(ValueError, "classification and detection"):
            Runner("model.onnx", "raft")

    def test_rejects_unavailable_backend(self):
        with self.assertRaisesRegex(ValueError, "unavailable in this build"):
            Runner("model.onnx", "yolov10", "__missing_backend__")

    @unittest.skipUnless(
        all(os.environ.get(key) for key in (
            "NEURIPLO_TEST_MODEL", "NEURIPLO_TEST_MODEL_TYPE", "NEURIPLO_TEST_IMAGE"
        )),
        "set NEURIPLO_TEST_MODEL, NEURIPLO_TEST_MODEL_TYPE and NEURIPLO_TEST_IMAGE",
    )
    def test_repeated_prediction(self):
        runner = Runner(os.environ["NEURIPLO_TEST_MODEL"],
                        os.environ["NEURIPLO_TEST_MODEL_TYPE"])
        first = runner.predict(os.environ["NEURIPLO_TEST_IMAGE"])
        second = runner.predict(os.environ["NEURIPLO_TEST_IMAGE"])
        self.assertEqual(first, second)
        json.dumps(first)

    @unittest.skipUnless(
        all(os.environ.get(key) for key in (
            "NEURIPLO_TEST_MODEL", "NEURIPLO_TEST_MODEL_TYPE", "NEURIPLO_TEST_IMAGE"
        )),
        "set model fixture environment variables to check image errors",
    )
    def test_missing_image_path(self):
        runner = Runner(os.environ["NEURIPLO_TEST_MODEL"],
                        os.environ["NEURIPLO_TEST_MODEL_TYPE"])
        with self.assertRaisesRegex(RuntimeError, "does/not/exist.png"):
            runner.predict("/path/that/does/not/exist.png")

    @unittest.skipUnless(
        all(os.environ.get(key) for key in (
            "NEURIPLO_TEST_MODEL", "NEURIPLO_TEST_MODEL_TYPE"
        )),
        "set model fixture environment variables to check model errors",
    )
    def test_missing_model_path(self):
        with self.assertRaises(RuntimeError):
            Runner("/path/that/does/not/exist.onnx",
                   os.environ["NEURIPLO_TEST_MODEL_TYPE"])


if __name__ == "__main__":
    unittest.main()
