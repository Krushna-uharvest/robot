#include <memory>
#include <queue>
#include <vector>
#include <string>
#include <sstream>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <sstream>

#include "rclcpp/rclcpp.hpp"
#include "geometry_msgs/msg/pose_stamped.hpp"
#include "geometry_msgs/msg/pose.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "std_msgs/msg/float32_multi_array.hpp"
#include "std_msgs/msg/string.hpp"
#include "std_msgs/msg/int32.hpp"
#include "std_msgs/msg/empty.hpp"
#include "tf2/LinearMath/Quaternion.h"
#include "tf2_ros/buffer.h"
#include "tf2_ros/transform_listener.h"
#include "rclcpp_action/rclcpp_action.hpp"
#include "nav2_msgs/action/navigate_to_pose.hpp"
#include "uharvest_msgs/msg/waypoint.hpp"
#include "uharvest_msgs/msg/waypoint_list.hpp"
#include "nav2_msgs/msg/behavior_tree_log.hpp"
#include "aruco_msgs/msg/marker_array.hpp"

using namespace std::chrono_literals;
using NavigateToPose = nav2_msgs::action::NavigateToPose;
using GoalHandleNavigate = rclcpp_action::ClientGoalHandle<NavigateToPose>;

// Internal representation of a named waypoint
struct Waypoint {
  int     id;
  uint8_t type;
  double  x;
  double  y;
  double  theta;
};

// Holds an incoming goal and its unique ID
struct PoseItem {
  geometry_msgs::msg::PoseStamped pose;
  int id;
};

class BrainNode : public rclcpp::Node {
public:
  BrainNode()
  : Node("brain_node_goal_queue"),
    tf_buffer_(this->get_clock()),
    tf_listener_(tf_buffer_),
    next_id_(0),
    current_waypoint_id(-1),
    current_waypoint_type(-1)
  {
    // Subscribe for raw goals [x,y,yaw]
    goal_set_sub_ = create_subscription<std_msgs::msg::Float32MultiArray>(
      "robot/navigation/goal/set", 10,
      std::bind(&BrainNode::on_goal_set, this, std::placeholders::_1));

    // Publishers
    path_pub_       = create_publisher<std_msgs::msg::Float32MultiArray>(
                        "robot/navigation/goal_queue", 10);
    current_pub_    = create_publisher<std_msgs::msg::Float32MultiArray>(
                        "robot/navigation/goal/get", 10);
    robot_pose_pub_ = create_publisher<std_msgs::msg::Float32MultiArray>(
                        "robot/pose/get", 10);

    bt_log_sub_ = this->create_subscription<nav2_msgs::msg::BehaviorTreeLog>(
      "/behavior_tree_log", 10,
      std::bind(&BrainNode::onBtLog, this, std::placeholders::_1));

    stuck_pub_ = this->create_publisher<std_msgs::msg::Int32>(
      "/robot/stuck", 10);

    // On‐demand queue GET
    goal_queue_get_sub_ = create_subscription<std_msgs::msg::Empty>(
      "robot/navigation/goal_queue/get", 10,
      std::bind(&BrainNode::on_goal_queue_get, this, std::placeholders::_1));

    // Navigation commands: pause, resume, cancel_current, cancel_all
    command_sub_ = create_subscription<std_msgs::msg::String>(
      "robot/navigation/command", 10,
      std::bind(&BrainNode::on_command, this, std::placeholders::_1));

    status_pub_ = create_publisher<std_msgs::msg::String>("/robot/status", 10);

    // Waypoint list topics
    waypoints_pub_     = create_publisher<uharvest_msgs::msg::WaypointList>("waypoints/list", 10);
    waypoints_pub_        = create_publisher<uharvest_msgs::msg::WaypointList>("/robot/waypoints/list", 10);
    waypoints_update_sub_ = create_subscription<uharvest_msgs::msg::WaypointList>(
      "/robot/waypoints/list/update", 10,
      std::bind(&BrainNode::on_waypoints_set, this, std::placeholders::_1));
    waypoints_get_sub_    = create_subscription<std_msgs::msg::Empty>(
      "/robot/waypoints/list/get", 10,
      std::bind(&BrainNode::on_waypoints_get, this, std::placeholders::_1));
    waypoints_append_sub_ = create_subscription<uharvest_msgs::msg::Waypoint>(
      "/robot/waypoints/list/append", 10,
      std::bind(&BrainNode::on_waypoint_append, this, std::placeholders::_1));
    waypoints_delete_sub_ = create_subscription<std_msgs::msg::Int32>(
      "/robot/waypoints/list/delete", 10,
      std::bind(&BrainNode::on_waypoints_delete, this, std::placeholders::_1));
    waypoint_goto_sub_    = create_subscription<std_msgs::msg::Int32>(
      "/robot/waypoints/goto", 10,
      std::bind(&BrainNode::on_waypoint_goto, this, std::placeholders::_1));

    // TF polling & buffered publishes
    tf_timer_      = create_wall_timer(50ms,   std::bind(&BrainNode::update_tf, this));
    publish_timer_ = create_wall_timer(500ms,  std::bind(&BrainNode::publish_buffered, this));

    this->declare_parameter<std::string>("waypoints_file", "/home/Uharvest/waypoints.txt");
    waypoints_file_ = this->get_parameter("waypoints_file").as_string();

    // Load any existing file of waypoints
    loadWaypointsFromFile();

    // Nav2 action client
    nav_client_ = rclcpp_action::create_client<NavigateToPose>(this, "navigate_to_pose");

    // === Docking/Undocking Integration ===
    aruco_marker_sub_ = this->create_subscription<aruco_msgs::msg::MarkerArray>(
      "/aruco_marker_array_topic", 10,
      std::bind(&BrainNode::aruco_marker_callback, this, std::placeholders::_1));

    dock_command_sub_ = this->create_subscription<std_msgs::msg::String>(
      "/robot/dock_command", 10,
      std::bind(&BrainNode::dock_command_callback, this, std::placeholders::_1));

    cmd_vel_pub_ = this->create_publisher<geometry_msgs::msg::Twist>("cmd_vel", 10);
    // In your constructor (auto_docking.cpp)
    battery_pct_sub_ = this->create_subscription<std_msgs::msg::Int32>(
      "/robot/power/battery", 10,
       std::bind(&BrainNode::battery_pct_callback, this, std::placeholders::_1));
    docking_status_pub_ = this->create_publisher<std_msgs::msg::String>(
        "/robot/docking_status", 10);
        std_msgs::msg::String status_msg;
        status_msg.data = "docking_started";
        docking_status_pub_->publish(status_msg);

        // When docking completes:
        status_msg.data = "docking_complete";
        docking_status_pub_->publish(status_msg);

        // When undocking starts:
        status_msg.data = "undocking_started";
        docking_status_pub_->publish(status_msg);

        // When undocking completes:
        status_msg.data = "undocking_complete";
        docking_status_pub_->publish(status_msg);
            docking_timer_ = this->create_wall_timer(
            100ms, std::bind(&BrainNode::docking_logic, this));
        }

  private:
    const std::vector<std::string> recovery_nodes_ = {
    "Spin", "BackUp", "DriveOnHeading", "Wait"
  };

  void loadWaypointsFromFile() {
    std::ifstream in(waypoints_file_);
    if (!in.is_open()) {
      RCLCPP_INFO(get_logger(), "No waypoint file found at '%s', starting fresh", waypoints_file_.c_str());
      return;
    }
    waypoint_list_.clear();
    next_id_ = 0;
    std::string line;
    while (std::getline(in, line)) {
      std::istringstream iss(line);
      Waypoint w;
      int type_int;
      if (!(iss >> w.id >> type_int >> w.x >> w.y >> w.theta)) {
        RCLCPP_WARN(get_logger(), "Skipping malformed line in %s: '%s'", waypoints_file_.c_str(), line.c_str());
        continue;
      }
      w.type = static_cast<uint8_t>(type_int);
      waypoint_list_.push_back(w);
      next_id_ = std::max(next_id_, w.id + 1);
    }
    in.close();
    RCLCPP_INFO(get_logger(), "Loaded %zu waypoints (next_id=%d) from %s",
                waypoint_list_.size(), next_id_, waypoints_file_.c_str());
  }

  void saveWaypointsToFile() {
    std::ofstream out(waypoints_file_, std::ios::trunc);
    if (!out.is_open()) {
      RCLCPP_ERROR(get_logger(), "Failed to open waypoint file '%s' for writing", waypoints_file_.c_str());
      return;
    }
    for (const auto &w : waypoint_list_) {
      out << w.id << ' '
          << static_cast<int>(w.type) << ' '
          << w.x << ' '
          << w.y << ' '
          << w.theta
          << '\n';
    }
    out.close();
    RCLCPP_INFO(get_logger(), "Saved %zu waypoints to %s",
                waypoint_list_.size(), waypoints_file_.c_str());
  }

  void publish_status(const std::string &text) {
    std_msgs::msg::String msg;
    msg.data = text;
    status_pub_->publish(msg);
  }

  // Raw goal callback
  void on_goal_set(const std_msgs::msg::Float32MultiArray::SharedPtr msg) {
    if (msg->data.size() < 3) {
      RCLCPP_WARN(get_logger(), "Need [x,y,yaw]");
      publish_status("WARN: Need [x,y,yaw]");
      return;
    }
    PoseItem item;
    item.pose.header.stamp    = now();
    item.pose.header.frame_id = "map";
    item.pose.pose.position.x = msg->data[0];
    item.pose.pose.position.y = msg->data[1];
    tf2::Quaternion q;
    q.setRPY(0, 0, msg->data[2]);
    item.pose.pose.orientation.x = q.x();
    item.pose.pose.orientation.y = q.y();
    item.pose.pose.orientation.z = q.z();
    item.pose.pose.orientation.w = q.w();
    item.id = next_id_++;
    goal_queue_.push(item);
    current_waypoint_id  = -1;
    current_waypoint_type = -1;
    RCLCPP_INFO(get_logger(), "Queued goal %d", item.id);
    publish_status(
      "INFO: Queued goal_id="   + std::to_string(item.id) +
      ", waypoint_id="  + std::to_string(current_waypoint_id) +
      ", waypoint_type=" + std::to_string(current_waypoint_type)
    );
    publish_path();
    if (goal_queue_.size() == 1 && !paused_) {
      send_next_goal();
    }
  }

  // Rebuild path message
  void publish_path() {
    std_msgs::msg::Float32MultiArray arr;
    arr.layout.dim.resize(2);
    arr.layout.dim[0].label  = "goals";
    arr.layout.dim[0].size   = goal_queue_.size();
    arr.layout.dim[0].stride = goal_queue_.size() * 4;
    arr.layout.dim[1].label  = "elements";
    arr.layout.dim[1].size   = 4;
    arr.layout.dim[1].stride = 4;
    arr.layout.data_offset   = 0;

    auto tmp = goal_queue_;
    while (!tmp.empty()) {
      auto &it = tmp.front();
      auto &o  = it.pose.pose.orientation;
      double siny = 2*(o.w*o.z + o.x*o.y);
      double cosy = 1 - 2*(o.y*o.y + o.z*o.z);
      double yaw  = std::atan2(siny, cosy);

      arr.data.push_back(it.pose.pose.position.x);
      arr.data.push_back(it.pose.pose.position.y);
      arr.data.push_back(yaw);
      arr.data.push_back(it.id);
      tmp.pop();
    }
    last_path_ = arr;
  }

  // Send next goal via Nav2 action
  void send_next_goal() {
    if (goal_queue_.empty()) return;
    if (!nav_client_->wait_for_action_server(1s)) {
      RCLCPP_ERROR(get_logger(), "Action server unavailable");
      publish_status("ERROR: Action server unavailable");
      return;
    }

    auto item = goal_queue_.front();
    NavigateToPose::Goal goal_msg;
    goal_msg.pose = item.pose;

    // publish current goal
    std_msgs::msg::Float32MultiArray cur;
    double yaw = std::atan2(
      2*(item.pose.pose.orientation.w*item.pose.pose.orientation.z),
      1 - 2*(item.pose.pose.orientation.z*item.pose.pose.orientation.z));
    cur.data = {
      (float)item.pose.pose.position.x,
      (float)item.pose.pose.position.y,
      (float)yaw
    };
    current_pub_->publish(cur);

    RCLCPP_INFO(get_logger(), "Sending goal %d", item.id);
    publish_status(
      "INFO: Sending goal waypoint_id="   + std::to_string(current_waypoint_id) +
      ", waypoint_type=" + std::to_string(current_waypoint_type)
    );

    rclcpp_action::Client<NavigateToPose>::SendGoalOptions opts;

    // Capture the goal handle when accepted/rejected
    opts.goal_response_callback =
      [this](std::shared_ptr<GoalHandleNavigate> gh) {
        if (!gh) {
          RCLCPP_ERROR(get_logger(), "Goal rejected by server");
          publish_status("ERROR: Goal rejected by server");
        } else {
          current_goal_handle_ = gh;
        }
      };

    // Handle result: succeeded, canceled, failed
    opts.result_callback =
      std::bind(&BrainNode::handle_result, this, std::placeholders::_1);

    nav_client_->async_send_goal(goal_msg, opts);
  }

  // Result callback
  void handle_result(const rclcpp_action::ClientGoalHandle<NavigateToPose>::WrappedResult & result) {
    using Code = rclcpp_action::ResultCode;
    int id = goal_queue_.empty() ? -1 : goal_queue_.front().id;

    if (result.code == Code::SUCCEEDED) {
      RCLCPP_INFO(get_logger(), "Goal %d succeeded", id);
      publish_status(
      "INFO: Goal succeeded, waypoint_id="   + std::to_string(current_waypoint_id) +
      ", waypoint_type=" + std::to_string(current_waypoint_type)
      );
      goal_queue_.pop();
      current_goal_handle_.reset();
      publish_path();

      

      delay_active_ = true;
      delay_timer_ = this->create_wall_timer(
        2s,
        [this]() {
          RCLCPP_INFO(get_logger(), "AFTER DELAY");
          delay_timer_->cancel();  // stop timer after one trigger
          delay_active_ = false;

          if (!paused_ && !goal_queue_.empty()) {
            send_next_goal();
          }
        });
      }
    else if (result.code == Code::CANCELED) {
      if (cancel_all_flag_) {
        RCLCPP_INFO(get_logger(), "All goals canceled");
        publish_status("INFO: All goals canceled");
        std::queue<PoseItem>().swap(goal_queue_);
        cancel_all_flag_ = false;
      }
      else if (cancel_current_flag_) {
        RCLCPP_INFO(get_logger(), "Canceled current goal %d", id);
        publish_status("INFO: Canceled current goal ");
        goal_queue_.pop();
        cancel_current_flag_ = false;
      }
      else if (paused_) {
        RCLCPP_INFO(get_logger(), "Paused goal %d", id);
        publish_status("INFO: Paused goal " + std::to_string(id));
      }
      else {
        RCLCPP_WARN(get_logger(), "Unexpected cancel of %d", id);
        publish_status("WARN: Unexpected cancel of " + std::to_string(id));

        std::queue<PoseItem>().swap(goal_queue_);
      }
      current_goal_handle_.reset();
      publish_path();
      if (!paused_ && !goal_queue_.empty()) {
        send_next_goal();
      }
    }
    else if (result.code == Code::ABORTED) {
      RCLCPP_WARN(get_logger(), "Goal aborted, retrying indefinitely...");
      publish_status("WARN: Goal aborted, retrying");

      // small delay before retrying to avoid spamming
      delay_active_ = true;
      delay_timer_ = this->create_wall_timer(
        2s,
        [this]() {
          delay_timer_->cancel();
          delay_active_ = false;
          if (!paused_) {
            RCLCPP_INFO(get_logger(), "Retrying goal");
            send_next_goal();   // resend the same goal again
          }
        });
    }
    else {
      RCLCPP_WARN(get_logger(), "Goal %d failed (code %d)", id, (int)result.code);
      publish_status("WARN: Goal " + std::to_string(id) + " failed (code " + std::to_string((int)result.code) + ")");
      std::queue<PoseItem>().swap(goal_queue_);
      current_goal_handle_.reset();
      publish_path();
    }
  }

  // TF → robot pose
  void update_tf() {
    geometry_msgs::msg::TransformStamped tfst;
    try {
      tfst = tf_buffer_.lookupTransform("map", "base_link", tf2::TimePointZero);
    } catch (...) {
      return;
    }
    auto &t = tfst.transform.translation;
    auto &o = tfst.transform.rotation;
    double siny = 2*(o.w*o.z + o.x*o.y);
    double cosy = 1 - 2*(o.y*o.y + o.z*o.z);
    double yaw  = std::atan2(siny, cosy);

    std_msgs::msg::Float32MultiArray p;
    p.data = { (float)t.x, (float)t.y, (float)yaw };
    last_pose_ = p;
    robot_pose_pub_->publish(last_pose_);
  }

  // Buffered publishes every 500ms
  void publish_buffered() {
    if (!last_current_.data.empty()) current_pub_->publish(last_current_);
    if (!last_pose_.data.empty())    robot_pose_pub_->publish(last_pose_);
  }

  // On‐demand GET for goal queue
  void on_goal_queue_get(const std_msgs::msg::Empty::SharedPtr) {
    publish_path();
    path_pub_->publish(last_path_);
    RCLCPP_INFO(get_logger(), "Published goal queue on demand");
    publish_status("INFO: Published goal queue on demand");
  }

  // Navigation commands
  void on_command(const std_msgs::msg::String::SharedPtr msg) {
    const auto &cmd = msg->data;
    if (cmd == "pause") {
      if (current_goal_handle_) {
        paused_ = true;
        nav_client_->async_cancel_goal(current_goal_handle_);
        RCLCPP_INFO(get_logger(), "Pausing current goal");
        publish_status("INFO: Pausing current goal");
      }
    }
    else if (cmd == "resume") {
      if (paused_) {
        paused_ = false;
        RCLCPP_INFO(get_logger(), "Resuming goals");
        publish_status("INFO: Resuming goals");
        if (!goal_queue_.empty()) send_next_goal();
      }
    }
    else if (cmd == "cancel_current") {
      if (current_goal_handle_) {
        cancel_current_flag_ = true;
        nav_client_->async_cancel_goal(current_goal_handle_);
        RCLCPP_INFO(get_logger(), "Canceling current goal");
        publish_status("INFO: Canceling current goal");
      }
    }
    else if (cmd == "cancel_all") {
      if (!goal_queue_.empty()) {
        cancel_all_flag_ = true;
        nav_client_->async_cancel_all_goals();
        RCLCPP_INFO(get_logger(), "Canceling all goals");
        publish_status("INFO: Canceling all goals");
      }
    }
    else {
      RCLCPP_WARN(get_logger(), "Unknown command '%s'", cmd.c_str());
      publish_status("Unknown command");
    }
  }

  // Load named waypoints from message
  void on_waypoints_set(const uharvest_msgs::msg::WaypointList::SharedPtr msg) {
    waypoint_list_.clear();
    for (const auto &wp : msg->waypoints) {
      Waypoint w;
      w.id    = wp.id;
      w.type  = wp.type;
      w.x     = wp.x;
      w.y     = wp.y;
      w.theta = wp.theta;
      waypoint_list_.push_back(w);
    }
    RCLCPP_INFO(get_logger(), "Waypoints set (%zu)", waypoint_list_.size());
    publish_status("INFO: Waypoints set (" + std::to_string(waypoint_list_.size()) + ")");
    saveWaypointsToFile();
  }

  // Publish named waypoints on demand
  void on_waypoints_get(const std_msgs::msg::Empty::SharedPtr) {
    uharvest_msgs::msg::WaypointList msg;
    for (const auto &w : waypoint_list_) {
      uharvest_msgs::msg::Waypoint wp;
      wp.id    = w.id;
      wp.type  = w.type;
      wp.x     = w.x;
      wp.y     = w.y;
      wp.theta = w.theta;
      msg.waypoints.push_back(wp);
    }
    waypoints_pub_->publish(msg);
    RCLCPP_INFO(get_logger(), "Published waypoints list");
    publish_status("INFO: Published waypoints list");
  }

  void on_waypoint_append(const uharvest_msgs::msg::Waypoint::SharedPtr msg) {
    Waypoint w{msg->id, msg->type, msg->x, msg->y, msg->theta};
    waypoint_list_.push_back(w);
    RCLCPP_INFO(get_logger(), "Appended waypoint %d", w.id);
    publish_status("INFO: Appended waypoint " + std::to_string(w.id));
    saveWaypointsToFile();  // ← persist
  }

  // Called on /robot/waypoints/list/delete
  void on_waypoints_delete(const std_msgs::msg::Int32::SharedPtr msg) {
    int id = msg->data;
    auto it = std::remove_if(waypoint_list_.begin(), waypoint_list_.end(),
                            [id](auto &w){ return w.id == id; });
    if (it != waypoint_list_.end()) {
      waypoint_list_.erase(it, waypoint_list_.end());
      RCLCPP_INFO(get_logger(), "Deleted waypoint %d", id);
      publish_status("INFO: Deleted waypoint " + std::to_string(id));
      saveWaypointsToFile();  // ← persist
    } else {
      RCLCPP_WARN(get_logger(), "No waypoint %d to delete", id);
      publish_status("WARN: No waypoint " + std::to_string(id) + " to delete");
    }
  }

  // Called on /robot/waypoints/goto
  void on_waypoint_goto(const std_msgs::msg::Int32::SharedPtr msg) {
    std_msgs::msg::Int32 goto_msg;
    goto_msg.data = msg->data;
    // reuse existing logic:
    on_waypoint_add(std::make_shared<std_msgs::msg::Int32>(goto_msg));
  }

  // Enqueue waypoint by ID
  void on_waypoint_add(const std_msgs::msg::Int32::SharedPtr msg) {
    int id = msg->data;
    auto it = std::find_if(
      waypoint_list_.begin(), waypoint_list_.end(),
      [id](auto &w){ return w.id == id; });
    if (it == waypoint_list_.end()) {
      RCLCPP_WARN(get_logger(), "No waypoint with id %d", id);
      publish_status("INFO: Enqueued waypoint " + std::to_string(it->id) + " (type " + std::to_string(it->type) + ")");
      return;
    }
    current_waypoint_id   = it->id;
    current_waypoint_type = it->type;
    PoseItem item;
    item.pose.header.stamp    = now();
    item.pose.header.frame_id = "map";
    item.pose.pose.position.x = it->x;
    item.pose.pose.position.y = it->y;
    tf2::Quaternion q; q.setRPY(0,0,it->theta);
    item.pose.pose.orientation.x = q.x();
    item.pose.pose.orientation.y = q.y();
    item.pose.pose.orientation.z = q.z();
    item.pose.pose.orientation.w = q.w();
    item.id = next_id_++;
    goal_queue_.push(item);

    RCLCPP_INFO(get_logger(),
                "Enqueued waypoint %d (type %u) as goal",
                it->id, it->type);
    publish_status("INFO: Enqueued waypoint " + std::to_string(it->id) + " (type " + std::to_string(it->type) + ")");

    publish_path();
    if (goal_queue_.size() == 1 && !paused_) {
      send_next_goal();
    }
  }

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
          stuck_msg.data = 1;
          stuck_pub_->publish(stuck_msg);
        }
        // Succeeded
        else if (evt.current_status == "SUCCESS") {
          RCLCPP_INFO(get_logger(),
                      "Recovery [%s] succeeded", evt.node_name.c_str());
          stuck_msg.data = 0;
          stuck_pub_->publish(stuck_msg);
        }
        // Failed
        else if (evt.current_status == "FAILURE") {
          RCLCPP_WARN(get_logger(),
                      "Recovery [%s] failed", evt.node_name.c_str());
        }
      }
    }
  }
// Docking

//   void aruco_marker_callback(const aruco_msgs::msg::MarkerArray::SharedPtr msg) {
//     bool found_100 = false, found_200 = false;
//     geometry_msgs::msg::Pose pose_100, pose_200;

//     for (const auto& marker : msg->markers) {
//         if (marker.id == 100) {
//             pose_100 = marker.pose.pose;
//             found_100 = true;
//         }
//         if (marker.id == 200) {
//             pose_200 = marker.pose.pose;
//             found_200 = true;
//         }
//     }

//     dock_marker_detected_ = found_100 && found_200;
//     if (dock_marker_detected_) {
//         // Average the positions for docking
//         dock_marker_pose_.position.x = (pose_100.position.x - pose_200.position.x) / 2.0;
//         dock_marker_pose_.position.y = (pose_100.position.y - pose_200.position.y) / 2.0;
//         dock_marker_pose_.position.z = (pose_100.position.z + pose_200.position.z) / 2.0;
//         RCLCPP_INFO(get_logger(),
//             "%f, %f, %f",
//             dock_marker_pose_.position.x,
//             dock_marker_pose_.position.y,
//             dock_marker_pose_.position.z);

        
//         // dock_marker_pose_.orientation = pose_100.orientation;
//     }
// }

//   void dock_command_callback(const std_msgs::msg::String::SharedPtr msg) {
//     if (msg->data == "dock") {
//       docking_active_ = true;
//       undocking_active_ = false;
//     } else if (msg->data == "undock") {
//       undocking_active_ = true;
//       docking_active_ = false;
//       undocking_counter_ = 0;
//     }
//   }

//   void docking_logic() {
//     // RCLCPP_INFO(this->get_logger(), "In docking logic function");
   
//     if (docking_active_ && dock_marker_detected_) {
//         double dx = dock_marker_pose_.position.x;
//         double dy = dock_marker_pose_.position.y;
//         double dz = dock_marker_pose_.position.z;
//         double distance = std::sqrt(dx*dx + dy*dy + dz*dz);
//         RCLCPP_INFO(get_logger(),
//             "%f",
//               distance);


//         geometry_msgs::msg::Twist cmd;
//         if (distance >= 0.28) { // Approach threshold
//             cmd.linear.x = 0.1;
//             // if(cmd.linear.x > 0.36){
//             //   cmd.linear.x = 0.1;
//             // }
//             cmd.angular.z = 0.5 * dy;
//             if(cmd.angular.z > 0.1){
//               cmd.angular.z = 0.1;
//             }
//             if(cmd.angular.z < -0.1){
//               cmd.angular.z = -0.1;
//             }
//             cmd_vel_pub_->publish(cmd);
//         } else {
//             cmd.linear.x = 0.0;
//             cmd.angular.z = 0.0;
//             cmd_vel_pub_->publish(cmd);
//             docking_active_ = false;
//             docked_ = true;
//             RCLCPP_INFO(this->get_logger(), "Docking complete.");
//         }
//     }

//     if (undocking_active_ && docked_) {
//         geometry_msgs::msg::Twist cmd;
//         if (undocking_counter_ < 100) {
//             cmd.linear.x = -0.1;
//             cmd.angular.z = 0.0;
//             cmd_vel_pub_->publish(cmd);
//             undocking_counter_++;
//         } else {
//             cmd.linear.x = 0.0;
//             cmd.angular.z = 0.0;
//             cmd_vel_pub_->publish(cmd);
//             undocking_active_ = false;
//             docked_ = false;
//             undocking_counter_ = 0;
//             RCLCPP_INFO(this->get_logger(), "Undocking complete.");
//         }
//     }
// }

//   void battery_pct_callback(const std_msgs::msg::Int32::SharedPtr msg) {
//     battery_percentage_ = msg->data;
//     if (battery_percentage_ <= 25 && !docking_active_ && !docked_) {
//         RCLCPP_WARN(this->get_logger(), "Battery at 0%%, initiating autonomous docking!");
//         docking_active_ = true;
//         undocking_active_ = false;
//     }
// }

  void aruco_marker_callback(const aruco_msgs::msg::MarkerArray::SharedPtr msg) {
    bool found_100 = false, found_200 = false;
    geometry_msgs::msg::Pose pose_100, pose_200;

    // Detect the two docking station markers
    for (const auto& marker : msg->markers) {
        if (marker.id == 100) {
            pose_100 = marker.pose.pose;
            found_100 = true;
        }
        if (marker.id == 200) {
            pose_200 = marker.pose.pose;
            found_200 = true;
        }
    }

    // Both markers must be detected for docking logic
    dock_marker_detected_ = found_100 && found_200;

    if (dock_marker_detected_) {
        // Compute center position of docking station
        dock_marker_pose_.position.x = (pose_100.position.x + pose_200.position.x) / 2.0;
        dock_marker_pose_.position.y = (pose_100.position.y + pose_200.position.y) / 2.0;
        dock_marker_pose_.position.z = (pose_100.position.z + pose_200.position.z) / 2.0;

        // Debug output
        RCLCPP_INFO(get_logger(),
            "Dock center position -> Y: %.3f",
                        dock_marker_pose_.position.y);
    }
}

void dock_command_callback(const std_msgs::msg::String::SharedPtr msg) {
    if (msg->data == "dock") {
        docking_active_ = true;
        undocking_active_ = false;
    } else if (msg->data == "undock") {
        undocking_active_ = true;
        docking_active_ = false;
        undocking_counter_ = 0;
    }
}

void docking_logic() {
    geometry_msgs::msg::Twist cmd;

    // === Docking behavior ===
    if (docking_active_) {
        if (dock_marker_detected_) {
            // Normal docking process
            double dx = dock_marker_pose_.position.x; // Left-right offset
            double dy = dock_marker_pose_.position.y; // Up-down offset
            double dz = dock_marker_pose_.position.z; // Forward distance

            // Calculate Euclidean distance to dock
            double dock_dist = std::sqrt(dx * dx + dy * dy + dz * dz);
            RCLCPP_INFO(get_logger(), "Dock Distance: %.3f", dock_dist);

            if (dock_dist > 0.28) {
                // Move forward slowly
                cmd.linear.x = 0.17;

                // Align robot heading
                cmd.angular.z = -3.5 * dx;
                if (cmd.angular.z > 0.4) cmd.angular.z = 0.4;
                if (cmd.angular.z < -0.4) cmd.angular.z = -0.4;

                cmd_vel_pub_->publish(cmd);
            } else {
                // Docking complete
                cmd.linear.x = 0.0;
                cmd.angular.z = 0.0;
                cmd_vel_pub_->publish(cmd);

                docking_active_ = false;
                docked_ = true;
                RCLCPP_INFO(this->get_logger(), "Docking complete. Robot is docked!");
            }
        } 
        else {
            // === Search behavior: Rotate slowly to find markers ===
            RCLCPP_WARN(this->get_logger(), "Dock markers not detected! Searching...");

            cmd.linear.x = 0.0;      // Stay in place
            cmd.angular.z = 0.1;     // Slowly rotate to scan for markers
            cmd_vel_pub_->publish(cmd);
        }
    }

    // === Undocking behavior ===
    if (undocking_active_ && docked_) {
        if (undocking_counter_ < 100) {
            cmd.linear.x = -0.1; // Reverse slowly
            cmd.angular.z = 0.0;
            cmd_vel_pub_->publish(cmd);
            undocking_counter_++;
        } else {
            // Stop after undocking
            cmd.linear.x = 0.0;
            cmd.angular.z = 0.0;
            cmd_vel_pub_->publish(cmd);

            undocking_active_ = false;
            docked_ = false;
            undocking_counter_ = 0;
            RCLCPP_INFO(this->get_logger(), "Undocking complete. Robot is free.");
        }
    }
}

void battery_pct_callback(const std_msgs::msg::Int32::SharedPtr msg) {
    battery_percentage_ = msg->data;
    if (battery_percentage_ <= 25 && !docking_active_ && !docked_) {
        RCLCPP_WARN(this->get_logger(), "Battery low (%d%%), initiating autonomous docking!", battery_percentage_);
        docking_active_ = true;
        undocking_active_ = false;
    }
}


  // === Members ===
  rclcpp::Subscription<std_msgs::msg::Float32MultiArray>::SharedPtr goal_set_sub_;
  rclcpp::Subscription<std_msgs::msg::Empty>::SharedPtr           goal_queue_get_sub_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr          command_sub_;

  rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr  path_pub_;
  rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr  current_pub_;
  rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr  robot_pose_pub_;

  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr status_pub_;

  rclcpp::TimerBase::SharedPtr tf_timer_, publish_timer_;
  tf2_ros::Buffer tf_buffer_;
  tf2_ros::TransformListener tf_listener_;
  rclcpp_action::Client<NavigateToPose>::SharedPtr nav_client_;

  std_msgs::msg::Float32MultiArray last_path_, last_current_, last_pose_;
  std::queue<PoseItem> goal_queue_;
  int next_id_;

  bool paused_{false};
  bool cancel_current_flag_{false};
  bool cancel_all_flag_{false};
  std::shared_ptr<GoalHandleNavigate> current_goal_handle_;

  std::vector<Waypoint> waypoint_list_;
  // Waypoint list (full list publisher + update/get)
  rclcpp::Publisher<uharvest_msgs::msg::WaypointList>::SharedPtr waypoints_pub_;          // /robot/waypoints/list
  rclcpp::Subscription<uharvest_msgs::msg::WaypointList>::SharedPtr waypoints_update_sub_; // /robot/waypoints/list/update
  rclcpp::Subscription<std_msgs::msg::Empty>::SharedPtr waypoints_get_sub_;    // /robot/waypoints/list/get

  // Waypoint‐specific operations
  rclcpp::Subscription<uharvest_msgs::msg::Waypoint>::SharedPtr waypoints_append_sub_; // /robot/waypoints/list/append
  rclcpp::Subscription<std_msgs::msg::Int32>::SharedPtr waypoints_delete_sub_; // /robot/waypoints/list/delete
  rclcpp::Subscription<std_msgs::msg::Int32>::SharedPtr waypoint_goto_sub_;    // /robot/waypoints/goto

  int current_waypoint_id;
  int current_waypoint_type;

  rclcpp::TimerBase::SharedPtr delay_timer_;
  bool delay_active_ = false;

  std::string waypoints_file_;

  rclcpp::Subscription<nav2_msgs::msg::BehaviorTreeLog>::SharedPtr bt_log_sub_;
  rclcpp::Publisher<std_msgs::msg::Int32>::SharedPtr    stuck_pub_;
  std_msgs::msg::Int32 stuck_msg;

  // === Docking/Undocking Members ===
  rclcpp::Subscription<aruco_msgs::msg::MarkerArray>::SharedPtr aruco_marker_sub_;
  rclcpp::Subscription<std_msgs::msg::String>::SharedPtr dock_command_sub_;
  rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr cmd_vel_pub_;
  rclcpp::TimerBase::SharedPtr docking_timer_;
  // In your class definition (auto_docking.cpp)
  rclcpp::Subscription<std_msgs::msg::Int32>::SharedPtr battery_pct_sub_;
  rclcpp::Publisher<std_msgs::msg::String>::SharedPtr docking_status_pub_;

  int battery_percentage_ = 100;

  geometry_msgs::msg::Pose dock_marker_pose_;
  bool dock_marker_detected_ = false;
  bool docking_active_ = false;
  bool undocking_active_ = false;
  bool docked_ = false;
  int undocking_counter_ = 0;
  bool initially_in_dock_ = false;
  bool aruco_msg_received_ = false;
  int docked_check_ = 0;
  double dock_dist_ = 0.0;

rclcpp::Publisher<std_msgs::msg::Int32>::SharedPtr rectify_flag_pub_;
rclcpp::Publisher<std_msgs::msg::Int32>::SharedPtr aruco_flag_pub_;

  };

int main(int argc, char **argv) {
  rclcpp::init(argc, argv);
  rclcpp::spin(std::make_shared<BrainNode>());
  rclcpp::shutdown();
  return 0;
}



