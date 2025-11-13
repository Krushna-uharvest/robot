// src/robot_motion_controller.cpp

#include <chrono>
#include <memory>
#include <string>
#include <sstream>
#include <unistd.h>
#include <sys/sysinfo.h>
#include <cstdlib>
#include <sys/ioctl.h>
#include <net/if.h>
#include <arpa/inet.h>

#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float32_multi_array.hpp"
#include "std_msgs/msg/float32.hpp"
#include "std_msgs/msg/int32_multi_array.hpp"
#include "std_msgs/msg/int32.hpp"
#include "std_msgs/msg/bool.hpp"
#include "std_msgs/msg/string.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "tf2/LinearMath/Quaternion.h"
#include "tf2_ros/transform_broadcaster.h"
#include "geometry_msgs/msg/transform_stamped.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"

#include <cmath>


using std::placeholders::_1;
using namespace std::chrono_literals;

std::string get_ip_for_iface(const std::string & if_name)
{
  int fd = socket(AF_INET, SOCK_DGRAM, 0);
  if (fd < 0) {
    perror("socket");
    return "unknown";
  }

  struct ifreq ifr;
  std::strncpy(ifr.ifr_name, if_name.c_str(), IFNAMSIZ-1);
  ifr.ifr_name[IFNAMSIZ-1] = '\0';

  if (ioctl(fd, SIOCGIFADDR, &ifr) < 0) {
    close(fd);
    return "unknown";
  }
  close(fd);

  struct sockaddr_in* addr = reinterpret_cast<struct sockaddr_in*>(&ifr.ifr_addr);
  return inet_ntoa(addr->sin_addr);
}


class RobotMotionController : public rclcpp::Node
{
public:
    RobotMotionController()
    : Node("robot_motion_controller")
    , tf_broadcaster_(this), filter_window_size_(5)
    {
        // motor & odom pubs
        motor_rps_publisher_ = create_publisher<std_msgs::msg::Float32MultiArray>("motor_rps", 10);
        odom_publisher_      = create_publisher<nav_msgs::msg::Odometry>("odom", 10);

        // cmd_vel, encoder, reset subs
        twist_subscription_   = create_subscription<geometry_msgs::msg::Twist>(
                                  "cmd_vel_smoothed", 10,
                                  std::bind(&RobotMotionController::cmd_vel_callback, this, _1));
        encoder_subscription_ = create_subscription<std_msgs::msg::Int32MultiArray>(
                                  "encoder_ticks", 10,
                                  std::bind(&RobotMotionController::encoder_callback, this, _1));
        reset_subscription_   = create_subscription<std_msgs::msg::Int32>(
                                  "reset_ticks", 10,
                                  std::bind(&RobotMotionController::reset_callback, this, _1));

        set_vel_subscription_   = create_subscription<geometry_msgs::msg::Twist>(
                                  "robot/velocity/set", 10,
                                  std::bind(&RobotMotionController::set_vel_callback, this, _1));

        distance_subscription_ = create_subscription<std_msgs::msg::Int32MultiArray>(
                                    "/distance", 10,
                                    std::bind(&RobotMotionController::distance_callback, this, _1));

        battery_voltage_sub_ = create_subscription<std_msgs::msg::Float32>(
            "/battery_voltage", 10,
            std::bind(&RobotMotionController::battery_voltage_callback, this, _1));

        charge_current_sub_ = create_subscription<std_msgs::msg::Float32>(
            "/charge_current", 10,
            std::bind(&RobotMotionController::charge_current_callback, this, _1));


        // 200 Hz TF broadcaster
        timer_200hz_ = create_wall_timer(5ms,
                       std::bind(&RobotMotionController::tf_callback, this));

        // 1 Hz combined status + power
        system_status_pub_ = create_publisher<std_msgs::msg::String>("/robot/system_status", 10);
        battery_pub_       = create_publisher<std_msgs::msg::Int32> ("/robot/power/battery", 10);
        charging_pub_      = create_publisher<std_msgs::msg::Bool>  ("/robot/power/charging", 10);
        emergency_pub_     = create_publisher<std_msgs::msg::Bool>  ("/robot/power/emergency", 10);
        status_timer_      = create_wall_timer(1s,
                              std::bind(&RobotMotionController::status_and_power_callback, this));
        distance_pub_       = create_publisher<std_msgs::msg::Float32> ("/robot/navigation/distance", 10);
        vl53l0x_scan_pub_ = create_publisher<sensor_msgs::msg::LaserScan>("/vl53l0x_scan", 10);


        velocity_pub_   = create_publisher<geometry_msgs::msg::Twist>("robot/velocity/get", 10);
        velocity_timer_ = create_wall_timer(
            50ms, std::bind(&RobotMotionController::publish_velocity_callback, this));

        // Vehicle params
        dt             = 0.02;
        wheel_radius   = 0.05;
        wheelbase      = 0.42;
        counts_per_rev = 66500;

        total_distance = 0;

        // Init odom covariances
        for (int i : {0,7,14,21,28,35}) {
            odom.pose.covariance[i] = (i<21)?1.0:0.5;
            odom.twist.covariance[i]= (i<21)?1.0:0.5;
        }
        odom.header.frame_id = "odom";
        odom.child_frame_id  = "base_link";

        // Reset state
        x = y = theta = 0.0;
        left_ticks_prev = right_ticks_prev = 0;
        sensor_buffers_.resize(3);
    }

private:
    // === Motion callbacks ===
    void cmd_vel_callback(const geometry_msgs::msg::Twist::SharedPtr msg)
    {
        vx = msg->linear.x;
        wz = msg->angular.z;
        left_rps  = (2*vx - wheelbase*wz) / (4*M_PI*wheel_radius);
        right_rps = (2*vx + wheelbase*wz) / (4*M_PI*wheel_radius);
        motor_rps_msg.data = {static_cast<float>(left_rps),
                              static_cast<float>(right_rps)};
        motor_rps_publisher_->publish(motor_rps_msg);
    }

    void set_vel_callback(const geometry_msgs::msg::Twist::SharedPtr msg)
    {
        vx = msg->linear.x;
        wz = msg->angular.z;
        left_rps  = (2*vx - wheelbase*wz) / (4*M_PI*wheel_radius);
        right_rps = (2*vx + wheelbase*wz) / (4*M_PI*wheel_radius);
        motor_rps_msg.data = {static_cast<float>(left_rps),
                              static_cast<float>(right_rps)};
        motor_rps_publisher_->publish(motor_rps_msg);
    }

    void encoder_callback(const std_msgs::msg::Int32MultiArray::SharedPtr msg)
    {
        int left_ticks  = msg->data[0];
        int right_ticks = msg->data[1];

        double left_dist  = (left_ticks  - left_ticks_prev)
                          * (2*M_PI*wheel_radius) / counts_per_rev;
        double right_dist = (right_ticks - right_ticks_prev)
                          * (2*M_PI*wheel_radius) / counts_per_rev;

        double delta_d     = (left_dist + right_dist) / 2.0;
        total_distance += abs(delta_d);
        double delta_theta = (right_dist - left_dist) / wheelbase;

        theta += delta_theta;
        x     += delta_d * std::cos(theta);
        y     += delta_d * std::sin(theta);

        left_ticks_prev  = left_ticks;
        right_ticks_prev = right_ticks;

        odom.header.stamp = now();
        odom.pose.pose.position.x = x;
        odom.pose.pose.position.y = y;
        odom.pose.pose.orientation.z = std::sin(theta/2.0);
        odom.pose.pose.orientation.w = std::cos(theta/2.0);
        odom.twist.twist.linear.x  = delta_d / dt;
        odom.twist.twist.angular.z = delta_theta / dt;
        odom_publisher_->publish(odom);
    }

    void reset_callback(const std_msgs::msg::Int32::SharedPtr msg)
    {
        if (msg->data == 1) {
            x = y = theta = 0.0;
            left_ticks_prev = right_ticks_prev = 0;
        }   
    }

    void tf_callback()
    {
        geometry_msgs::msg::TransformStamped t;
        t.header.stamp    = now();
        t.header.frame_id = "odom";
        t.child_frame_id  = "base_link";
        t.transform.translation.x = x;
        t.transform.translation.y = y;
        t.transform.rotation.z    = std::sin(theta/2.0);
        t.transform.rotation.w    = std::cos(theta/2.0);
        tf_broadcaster_.sendTransform(t);
    }

    // === Combined status & power @ 1 Hz ===
    void status_and_power_callback()
    {
        // -- system status --
        char hn[256]; std::string host="unknown";
        if (gethostname(hn,sizeof(hn))==0) host=hn;
        std::string ip = get_ip_for_iface("wlan0");
        struct sysinfo info; std::string up="unknown";
        if (sysinfo(&info)==0){
            long s=info.uptime;
            int d=s/86400, h=(s%86400)/3600, m=(s%3600)/60, sec=s%60;
            std::ostringstream os; os<<d<<"d "<<h<<"h "<<m<<"m "<<sec<<"s";
            up=os.str();
        }
        const char* d=getenv("ROS_DISTRO");
        std::string distro = d?d:"unknown";

        std_msgs::msg::String status_msg;
        {
          std::ostringstream ss;
          ss<<"hostname: "<<host
            <<"; ip: "<<ip
            <<"; uptime: "<<up
            <<"; ros2_distro: "<<distro;
          status_msg.data = ss.str();
        }
        system_status_pub_->publish(status_msg);

        // -- Filtered power status --
        float filtered_voltage = 0.0f;
        if (!battery_voltage_buffer_.empty()) {
            for (auto v : battery_voltage_buffer_) filtered_voltage += v;
            filtered_voltage /= battery_voltage_buffer_.size();
        }

        float filtered_current = 0.0f;
        if (!charge_current_buffer_.empty()) {
            for (auto v : charge_current_buffer_) filtered_current += v;
            filtered_current /= charge_current_buffer_.size();
        }

        // Map battery voltage to percentage (28.0 -> 100, 25.6 -> 0)
        int battery_percentage = 0;
        if (filtered_voltage >= 28.0f) {
            battery_percentage = 100;
        } else if (filtered_voltage <= 25.6f) {
            battery_percentage = 0;
        } else {
            float pct = (filtered_voltage - 25.6f) / (28.0f - 25.6f) * 100.0f;
            // Round to nearest 25%
            int steps = static_cast<int>((pct + 12.5f) / 25.0f);
            battery_percentage = std::clamp(steps * 25, 0, 100);
        }

        std_msgs::msg::Int32 batt_msg;
        batt_msg.data = battery_percentage;
        battery_pub_->publish(batt_msg);

        std_msgs::msg::Bool chg_msg;
        chg_msg.data = (filtered_current > 1.0f);
        charging_pub_->publish(chg_msg);

        std_msgs::msg::Bool emg_msg;
        emg_msg.data = false;  // leave unchanged
        emergency_pub_->publish(emg_msg);

        std_msgs::msg::Float32 dist_msg;
        dist_msg.data = static_cast<float>(total_distance);
        distance_pub_->publish(dist_msg);
    }

    void publish_velocity_callback()
    {
        // Pull the latest twist from your odom message:
        auto msg = geometry_msgs::msg::Twist();
        msg.linear  = odom.twist.twist.linear;
        msg.angular = odom.twist.twist.angular;
        velocity_pub_->publish(msg);
    }

    void distance_callback(const std_msgs::msg::Int32MultiArray::SharedPtr msg)
    {
        if (msg->data.size() < 3) {
            RCLCPP_WARN(this->get_logger(), "Distance message has less than 3 values!");
            return;
        }

        // Apply moving average filter
        std::vector<float> filtered(3, std::numeric_limits<float>::infinity());

        for (size_t i = 0; i < 3; ++i) {
            int raw_value = msg->data[i];
            if (raw_value != -1) {
                sensor_buffers_[i].push_back(raw_value);
                if (sensor_buffers_[i].size() > filter_window_size_) {
                    sensor_buffers_[i].pop_front();
                }

                // Compute average
                float sum = 0.0;
                for (auto v : sensor_buffers_[i]) sum += v;
                filtered[i] = sum / sensor_buffers_[i].size() / 1000.0;  // convert mm to meters
            } else if (!sensor_buffers_[i].empty()) {
                // If reading is invalid, use last known average
                float sum = 0.0;
                for (auto v : sensor_buffers_[i]) sum += v;
                filtered[i] = sum / sensor_buffers_[i].size() / 1000.0;
            }
        }

        // Build LaserScan message
        sensor_msgs::msg::LaserScan scan_msg;
        scan_msg.header.stamp = this->now();
        scan_msg.header.frame_id = "base_link";
        scan_msg.angle_min = -0.523;
        scan_msg.angle_max = 0.523;
        scan_msg.angle_increment = (scan_msg.angle_max - scan_msg.angle_min) / 2.0;
        scan_msg.time_increment = 0.0;
        scan_msg.scan_time = 0.1;
        scan_msg.range_min = 0.02;
        scan_msg.range_max = 2.0;

        scan_msg.ranges.resize(3, std::numeric_limits<float>::infinity());
        
        scan_msg.ranges[0] = filtered[2];  // right
        scan_msg.ranges[1] = filtered[1];  // front
        scan_msg.ranges[2] = filtered[0];  // left

        vl53l0x_scan_pub_->publish(scan_msg);
    }

    void battery_voltage_callback(const std_msgs::msg::Float32::SharedPtr msg)
    {
        // Add new sample
        battery_voltage_buffer_.push_back(msg->data);
        if (battery_voltage_buffer_.size() > 20) {
            battery_voltage_buffer_.pop_front();
        }
    }

    void charge_current_callback(const std_msgs::msg::Float32::SharedPtr msg)
    {
        // Add new sample
        charge_current_buffer_.push_back(msg->data);
        if (charge_current_buffer_.size() > 20) {
            charge_current_buffer_.pop_front();
        }
    }


    // === Members ===
    // motion
    rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr motor_rps_publisher_;
    rclcpp::Publisher<nav_msgs::msg::Odometry>           ::SharedPtr odom_publisher_;
    rclcpp::Subscription<geometry_msgs::msg::Twist>      ::SharedPtr twist_subscription_;
    rclcpp::Subscription<std_msgs::msg::Int32MultiArray> ::SharedPtr encoder_subscription_;
    rclcpp::Subscription<std_msgs::msg::Int32>           ::SharedPtr reset_subscription_;
    rclcpp::TimerBase                                    ::SharedPtr timer_200hz_;
    tf2_ros::TransformBroadcaster                           tf_broadcaster_;
    rclcpp::Publisher<std_msgs::msg::Float32>::SharedPtr distance_pub_;
    rclcpp::Subscription<geometry_msgs::msg::Twist>      ::SharedPtr set_vel_subscription_;

    rclcpp::Publisher<geometry_msgs::msg::Twist>::SharedPtr velocity_pub_;
    rclcpp::TimerBase::SharedPtr                      velocity_timer_;

    // status & power
    rclcpp::Publisher<std_msgs::msg::String>::SharedPtr system_status_pub_;
    rclcpp::Publisher<std_msgs::msg::Int32> ::SharedPtr battery_pub_;
    rclcpp::Publisher<std_msgs::msg::Bool>  ::SharedPtr charging_pub_;
    rclcpp::Publisher<std_msgs::msg::Bool>  ::SharedPtr emergency_pub_;
    rclcpp::TimerBase                      ::SharedPtr status_timer_;
    rclcpp::Subscription<std_msgs::msg::Int32MultiArray>::SharedPtr distance_subscription_;
    rclcpp::Publisher<sensor_msgs::msg::LaserScan>::SharedPtr vl53l0x_scan_pub_;

    // battery & charging info
    rclcpp::Subscription<std_msgs::msg::Float32>::SharedPtr battery_voltage_sub_;
    rclcpp::Subscription<std_msgs::msg::Float32>::SharedPtr charge_current_sub_;

    float battery_voltage_{0.0f};
    float charge_current_{0.0f};

    // === Members (add these) ===
    std::deque<float> battery_voltage_buffer_;
    std::deque<float> charge_current_buffer_;


    // state
    double x{0.0}, y{0.0}, theta{0.0};
    double dt, wheel_radius, wheelbase;
    int counts_per_rev;
    int left_ticks_prev{0}, right_ticks_prev{0};
    float left_rps{0.0f}, right_rps{0.0f};
    std_msgs::msg::Float32MultiArray motor_rps_msg;
    nav_msgs::msg::Odometry odom;
    double vx;
    double wz;
    double total_distance;
    std::vector<std::deque<int>> sensor_buffers_;
    size_t filter_window_size_;
};

int main(int argc, char *argv[])
{
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<RobotMotionController>());
    rclcpp::shutdown();
    return 0;
}
