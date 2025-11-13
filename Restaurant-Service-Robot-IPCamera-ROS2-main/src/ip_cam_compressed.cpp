#include <memory>
#include <string>
#include <atomic>
#include <vector>

#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/compressed_image.hpp"
#include <opencv2/opencv.hpp>

using namespace std::chrono_literals;

class CameraNode : public rclcpp::Node
{
public:
  explicit CameraNode(const std::string &device_path)
  : Node("usb_camera_node"), running_(true)
  {
    // Best-effort QoS for compressed image transport
    rclcpp::QoS qos_profile(1);
    qos_profile.best_effort();
    publisher_ = this->create_publisher<sensor_msgs::msg::CompressedImage>(
      "/usb_cam_image/compressed", qos_profile);

    // Store device path and start ROS timer at 20 Hz (50ms)
    device_path_ = device_path;
    timer_ = this->create_wall_timer(
      50ms, std::bind(&CameraNode::timerCallback, this));
  }

  ~CameraNode()
  {
    running_ = false;
    if (cap_.isOpened()) cap_.release();
    cv::destroyAllWindows();
  }

private:
  void timerCallback()
  {
    if (!running_) return;

    // Open camera if not already open
    if (!cap_.isOpened()) {
      try {
        int index = std::stoi(device_path_);
        cap_.open(index);
      } catch (...) {
        cap_.open(device_path_);
      }

      if (!cap_.isOpened()) {
        RCLCPP_ERROR(this->get_logger(), "Failed to open camera: %s", device_path_.c_str());
        return;
      }

      RCLCPP_INFO(this->get_logger(), "Camera opened: %s", device_path_.c_str());
      cap_.set(cv::CAP_PROP_BUFFERSIZE, 1);
      cap_.set(cv::CAP_PROP_FRAME_WIDTH, 640);
      cap_.set(cv::CAP_PROP_FRAME_HEIGHT, 480);
      cap_.set(cv::CAP_PROP_FPS, 10);
    }

    cv::Mat frame;
    if (!cap_.read(frame)) {
      RCLCPP_WARN(this->get_logger(), "Frame capture failed, retrying...");
      cap_.release();
      return;
    }

    // JPEG compression settings
    std::vector<uchar> buffer;
    std::vector<int> params = {
      cv::IMWRITE_JPEG_QUALITY, 60,
      cv::IMWRITE_JPEG_PROGRESSIVE, 1,
      cv::IMWRITE_JPEG_OPTIMIZE, 1
    };
    cv::imencode(".jpg", frame, buffer, params);

    sensor_msgs::msg::CompressedImage msg;
    msg.header.stamp = now();
    msg.format = "jpeg";
    msg.data = std::move(buffer);
    publisher_->publish(msg);
  }

  rclcpp::Publisher<sensor_msgs::msg::CompressedImage>::SharedPtr publisher_;
  rclcpp::TimerBase::SharedPtr timer_;
  cv::VideoCapture cap_;
  std::string device_path_;
  std::atomic<bool> running_;
};

int main(int argc, char **argv)
{
  rclcpp::init(argc, argv);

  if (argc != 3 || std::string(argv[1]) != "--cam") {
    RCLCPP_ERROR(rclcpp::get_logger("rclcpp"),
                 "Usage: usb_camera_node --cam <device_path_or_index>");
    return 1;
  }

  auto node = std::make_shared<CameraNode>(argv[2]);
  rclcpp::spin(node);
  rclcpp::shutdown();
  return 0;
}
