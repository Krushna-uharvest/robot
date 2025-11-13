#include <memory>
#include <string>
#include <thread>
#include <atomic>
#include <chrono>
#include <vector>
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/compressed_image.hpp"
#include <opencv2/opencv.hpp>
#include <cv_bridge/cv_bridge.hpp>

class CameraNode : public rclcpp::Node
{
public:
  explicit CameraNode(const std::string &ip)
    : Node("ip_camera_node"), running_(true)
  {
    // Publisher with minimal buffering and best-effort (UDP-like) QoS
    rclcpp::QoS qos_profile(1);
    qos_profile.best_effort();
    publisher_ = this->create_publisher<sensor_msgs::msg::CompressedImage>(
      "/ip_stream_image/compressed", qos_profile);

    // Use UDP transport for RTSP and drop-old frames
    gst_pipeline_ =
      "rtspsrc location=rtsp://" + ip + "/ch01.264 protocols=udp latency=0 ! "
      "rtph264depay ! avdec_h264 ! videoconvert ! "
      "appsink drop=true max-buffers=1 sync=false";

    RCLCPP_INFO(this->get_logger(), "Using UDP pipeline: %s", gst_pipeline_.c_str());

    // Start capture thread
    capture_thread_ = std::thread(&CameraNode::captureLoop, this);
  }

  ~CameraNode()
  {
    running_ = false;
    if (capture_thread_.joinable()) {
      capture_thread_.join();
    }
  }

private:
  void captureLoop()
  {
    cv::VideoCapture cap;
    while (rclcpp::ok() && running_) {
      if (!cap.isOpened()) {
        if (!cap.open(gst_pipeline_, cv::CAP_GSTREAMER)) {
          RCLCPP_ERROR(get_logger(), "Failed to open UDP pipeline, retrying in 1s...");
          std::this_thread::sleep_for(std::chrono::seconds(1));
          continue;
        }
        RCLCPP_INFO(get_logger(), "UDP pipeline opened");
      }

      cv::Mat frame;
      if (!cap.read(frame)) {
        RCLCPP_WARN_THROTTLE(get_logger(), *get_clock(), 2000,
          "Read failed, reconnecting UDP pipeline...");
        cap.release();
        continue;
      }

      // Optimized JPEG compression: quality=60, progressive, Huffman optimize
      std::vector<uchar> buffer;
      std::vector<int> params{
          cv::IMWRITE_JPEG_QUALITY, 60,
          cv::IMWRITE_JPEG_PROGRESSIVE, 1,
          cv::IMWRITE_JPEG_OPTIMIZE, 1
      };
      cv::imencode(".jpg", frame, buffer, params);

      sensor_msgs::msg::CompressedImage msg;
      msg.header.stamp = this->now();
      msg.format = "jpeg";
      msg.data = std::move(buffer);
      publisher_->publish(msg);
    }
  }

  rclcpp::Publisher<sensor_msgs::msg::CompressedImage>::SharedPtr publisher_;
  std::string gst_pipeline_;
  std::thread capture_thread_;
  std::atomic<bool> running_;
};

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);
  if (argc != 3 || std::string(argv[1]) != "--ip") {
    RCLCPP_ERROR(rclcpp::get_logger("rclcpp"),
      "Usage: ip_cam_node --ip <CAMERA_IP>");
    return 1;
  }
  auto node = std::make_shared<CameraNode>(argv[2]);
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
