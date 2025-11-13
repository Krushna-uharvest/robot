#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/float32_multi_array.hpp"
#include "std_msgs/msg/int32_multi_array.hpp"
//#include "sensor_msgs/msg/laser_scan.hpp"
#include "geometry_msgs/msg/twist.hpp"
#include "std_msgs/msg/int32.hpp"
#include "std_msgs/msg/bool.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "tf2/LinearMath/Quaternion.h"
#include "tf2_ros/transform_broadcaster.h"
#include "geometry_msgs/msg/transform_stamped.hpp"
#include <cmath>

using std::placeholders::_1;

void update_stats(float x, float &mean, int &n) {
    if (n == 1) {
        mean = x;
    } else {
        float old_mean = mean;
        mean = old_mean + (x - old_mean) / n;
    }
}

// MODIFIED FOR NEW ROBOT (FLOOR SENSOR REMOVED)
class RobotMotionController : public rclcpp::Node
{
public:
    RobotMotionController() : Node("robot_motion_controller"), tf_broadcaster_(this)
    {
        motor_rps_publisher_ = this->create_publisher<std_msgs::msg::Float32MultiArray>("motor_rps", 10);
        odom_publisher_ = this->create_publisher<nav_msgs::msg::Odometry>("odom", 10);

        twist_subscription_ = this->create_subscription<geometry_msgs::msg::Twist>(
            "cmd_vel", 10, std::bind(&RobotMotionController::cmd_vel_callback, this, _1));

        encoder_subscription_ = this->create_subscription<std_msgs::msg::Int32MultiArray>(
            "encoder_ticks", 10, std::bind(&RobotMotionController::encoder_callback, this, _1));

        reset_subscription_ = this->create_subscription<std_msgs::msg::Int32>(
            "reset_ticks", 10, std::bind(&RobotMotionController::reset_callback, this, _1));

        mode_sub_ = this->create_subscription<std_msgs::msg::Int32>(
            "mode", 10, std::bind(&RobotMotionController::mode_callback, this, std::placeholders::_1));

        timer_200hz_ = this->create_wall_timer(
            std::chrono::milliseconds(5), std::bind(&RobotMotionController::tf_callback, this));

        is_idle_ = true;
        idle_publisher_= this->create_publisher<std_msgs::msg::Bool>("idle_bool",10);

        encoder_floor_status_pub_ = this->create_publisher<std_msgs::msg::Int32>("controllers_connected_status", 10);

        dt = 0.02;
        wheel_radius = 0.05;
        wheelbase = 0.44;
        counts_per_rev = 66500;

        maximum_possible_voltage_ = 25200;
        minimum_possible_voltage_ = 22200;
        array_size_ = 30;
        battery_subscriber_ = create_subscription<std_msgs::msg::Int32>(
            "battery_publisher", 10,  std::bind(&RobotMotionController::batteryCallback, this, std::placeholders::_1));
        battery_percentage_publisher_ = create_publisher<std_msgs::msg::Int32>(
            "battery_percentage", 10);

        rgb_pub_ = create_publisher<std_msgs::msg::Int32MultiArray>("rgb_status", 10);

        battery_timer_ = this->create_wall_timer(std::chrono::milliseconds(1000), std::bind(&RobotMotionController::battery_timer_callback, this));
        
        cmd_vel_rxed = false;
        voltage_temp = 25200;

        // Initialize odometry covariance
        for (int i : {0, 7, 14, 21, 28, 35}) {
            odom.pose.covariance[i] = (i < 21) ? 0.1 : 0.05;
            odom.twist.covariance[i] = (i < 21) ? 0.1 : 0.05;
        }
        odom.header.frame_id = "odom";
        odom.child_frame_id = "base_link";
        odom.pose.pose.position.z = 0.0;
        odom.pose.pose.orientation.x = 0.0;
        odom.pose.pose.orientation.y = 0.0;

        encoder_callback_flag = false;
    }

private:
    void mode_callback(const std_msgs::msg::Int32::SharedPtr msg)
    {
        robot_mode = msg->data;
    }

    void cmd_vel_callback(const geometry_msgs::msg::Twist::SharedPtr msg)
    {
        is_idle_ = false;
        cmd_vel_rxed = true;
        if (msg->linear.x == 0.0 && msg->angular.z == 0.0) {
            cmd_vel_rxed = false;
        }
        
        left_rps = ((2 * msg->linear.x) - (wheelbase * (msg->angular.z))) / (2 * 2 * 3.14 * wheel_radius);
        right_rps = ((2 * msg->linear.x) + (wheelbase * (msg->angular.z))) / (2 * 2 * 3.14 * wheel_radius);

        motor_rps_msg.data = {left_rps, right_rps};
        motor_rps_publisher_->publish(motor_rps_msg);

        // RCLCPP_INFO(
        //     this->get_logger(),
        //     "Wheel speeds: Left = %.2f RPS, Right = %.2f RPS",
        //     left_rps, right_rps
        // );
    }

    void encoder_callback(const std_msgs::msg::Int32MultiArray::SharedPtr msg)
    {
        encoder_callback_flag = true;
        left_ticks_curr = msg->data[0];
        right_ticks_curr = msg->data[1];

        left_distance = (left_ticks_curr - left_ticks_prev) * (2 * M_PI * wheel_radius) / counts_per_rev;
        right_distance = (right_ticks_curr - right_ticks_prev) * (2 * M_PI * wheel_radius) / counts_per_rev;

        delta_distance = (left_distance + right_distance) / 2;
        delta_theta = (right_distance - left_distance) / wheelbase;

        x += delta_distance * cos(theta);
        y += delta_distance * sin(theta);
        theta += delta_theta;

        left_ticks_prev = left_ticks_curr;
        right_ticks_prev = right_ticks_curr;

        odom.header.stamp = this->now();
        odom.pose.pose.position.x = x;
        odom.pose.pose.position.y = y;
        odom.pose.pose.orientation.z = sin(theta / 2);
        odom.pose.pose.orientation.w = cos(theta / 2);
        odom.twist.twist.linear.x = delta_distance / dt;
        odom.twist.twist.angular.z = delta_theta / dt;

    //     RCLCPP_INFO(
    //   this->get_logger(),
    //   "Odometry: pose(x,y) = (%.3f, %.3f), orientation = (%.3f)",
    //   odom.pose.pose.position.x,
    //   odom.pose.pose.position.y,
    //   odom.pose.pose.orientation.z
    // );

        odom_publisher_->publish(odom);
    }

    void reset_callback(const std_msgs::msg::Int32::SharedPtr msg)
    {
        if (msg->data == 1)
        {
            x = 0.0;
            y = 0.0;
            theta = 0.0;
            left_ticks_prev = 0;
            right_ticks_prev = 0;
        }
    }

    void tf_callback()
    {
        transform.header.stamp = this->now();
        transform.header.frame_id = "odom";
        transform.child_frame_id = "base_link";
        transform.transform.translation.x = x;
        transform.transform.translation.y = y;
        transform.transform.rotation.z = sin(theta / 2);
        transform.transform.rotation.w = cos(theta / 2);

        tf_broadcaster_.sendTransform(transform);
    }

    void batteryCallback(const std_msgs::msg::Int32::SharedPtr msg) {
        voltage_temp = msg->data;
    }

    double calculateAverageVoltage() {
        double sum = 0;
        for (const auto& voltage : voltage_data_) {
            sum += voltage;
        }
        return sum/voltage_data_.size();
    }

    double calculateBatteryPercentage(double current_voltage) {
        double battery_percentage = (current_voltage - minimum_possible_voltage_) / (maximum_possible_voltage_ - minimum_possible_voltage_) * 100;
        return std::max(0.0, std::min(100.0, battery_percentage));
    }

    void battery_timer_callback() {
        if(cmd_vel_rxed == false){
            voltage_data_.push_back(voltage_temp);
            if (voltage_data_.size() == array_size_) {
                double average_voltage = calculateAverageVoltage();
                int battery_percentage = round(calculateBatteryPercentage(average_voltage));
                auto battery_percentage_msg = std_msgs::msg::Int32();
                battery_percentage_msg.data = battery_percentage;
                battery_percentage_publisher_->publish(battery_percentage_msg);
                voltage_data_.clear();
            }
            if(is_idle_ == false){
                is_idle_ = true;
                idle_msg.data = is_idle_;
                idle_publisher_->publish(idle_msg);
            }   
        } else {
            is_idle_ = false;
            idle_msg.data = is_idle_;
            idle_publisher_->publish(idle_msg);
        }

        // Since the floor sensor is removed, we only check encoder callback now.
        if (!encoder_callback_flag){
            // If encoder not updated, set status to indicate encoder missing
            encoder_floor_status_msg.data = 1;
        } else {
            // All okay
            encoder_floor_status_msg.data = 0;
        }
        encoder_floor_status_pub_->publish(encoder_floor_status_msg);

        encoder_callback_flag = false;
        cmd_vel_rxed = false;  
    }


    rclcpp::TimerBase::SharedPtr timer_200hz_;  // Timer for 200Hz callback
    
    tf2_ros::TransformBroadcaster tf_broadcaster_;

    rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr motor_rps_publisher_;
    rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr odom_publisher_;
    rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr twist_subscription_;
    rclcpp::Subscription<std_msgs::msg::Int32>::SharedPtr reset_subscription_;
    rclcpp::Subscription<std_msgs::msg::Int32MultiArray>::SharedPtr encoder_subscription_;
    rclcpp::Subscription<std_msgs::msg::Int32>::SharedPtr mode_sub_;

    double x = 0.0, y = 0.0, theta = 0.0;
    int left_ticks_prev = 0, right_ticks_prev = 0;

    geometry_msgs::msg::TransformStamped transform;
    nav_msgs::msg::Odometry odom;
    std_msgs::msg::Float32MultiArray motor_rps_msg;
    int left_ticks_curr = 0, right_ticks_curr = 0;

    double dt;
    double wheel_radius;
    double wheelbase;
    int counts_per_rev;

    double left_distance = 0.0;
    double right_distance = 0.0;

    double delta_distance = 0.0;
    double delta_theta = 0.0;

    float left_rps = 0.0, right_rps = 0.0;
    
    std::vector<int> voltage_data_;
    int maximum_possible_voltage_;
    int minimum_possible_voltage_;
    long unsigned array_size_;
    rclcpp::Subscription<std_msgs::msg::Int32>::SharedPtr battery_subscriber_;
    rclcpp::Publisher<std_msgs::msg::Int32>::SharedPtr battery_percentage_publisher_;
    rclcpp::Publisher<std_msgs::msg::Int32MultiArray>::SharedPtr rgb_pub_;
    bool cmd_vel_rxed;
    rclcpp::TimerBase::SharedPtr battery_timer_;
    int voltage_temp;
    
    //idle check
    bool is_idle_;
    rclcpp::Publisher<std_msgs::msg::Bool>::SharedPtr idle_publisher_;
    std_msgs::msg::Bool idle_msg;

    bool encoder_callback_flag;

    rclcpp::Publisher<std_msgs::msg::Int32>::SharedPtr encoder_floor_status_pub_;
    std_msgs::msg::Int32 encoder_floor_status_msg;

    int robot_mode = 0;
};

int main(int argc, char *argv[])
{
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<RobotMotionController>());
    rclcpp::shutdown();
    return 0;
}
