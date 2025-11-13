#include "rclcpp/rclcpp.hpp"
#include "nav2_msgs/msg/behavior_tree_log.hpp"

class RecoveryDetector : public rclcpp::Node {
public:
  RecoveryDetector()
  : Node("recovery_detector")
  {
    bt_log_sub_ = this->create_subscription<nav2_msgs::msg::BehaviorTreeLog>(
      "/behavior_tree_log", 10,
      std::bind(&RecoveryDetector::onBtLog, this, std::placeholders::_1));
  }

private:
  // List of BT node names that correspond to recoveries
  const std::vector<std::string> recovery_nodes_ = {
    "Spin", "BackUp", "DriveOnHeading", "Wait"
  };

  void onBtLog(const nav2_msgs::msg::BehaviorTreeLog::SharedPtr msg) {
    for (const auto &evt : msg->event_log) {
      // Check if this is a recovery node
      if (std::find(
            recovery_nodes_.begin(),
            recovery_nodes_.end(),
            evt.node_name) != recovery_nodes_.end())
      {
        // Started
        if (evt.previous_status == "IDLE" && evt.current_status == "RUNNING") {
          RCLCPP_INFO(get_logger(),
                      "Recovery [%s] started", evt.node_name.c_str());
        }
        // Succeeded
        else if (evt.current_status == "SUCCESS") {
          RCLCPP_INFO(get_logger(),
                      "Recovery [%s] succeeded", evt.node_name.c_str());
        }
        // Failed
        else if (evt.current_status == "FAILURE") {
          RCLCPP_WARN(get_logger(),
                      "Recovery [%s] failed", evt.node_name.c_str());
        }
      }
    }
  }

  rclcpp::Subscription<nav2_msgs::msg::BehaviorTreeLog>::SharedPtr bt_log_sub_;
};

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<RecoveryDetector>());
  rclcpp::shutdown();
  return 0;
}
