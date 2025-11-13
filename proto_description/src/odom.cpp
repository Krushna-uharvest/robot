#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/int32_multi_array.hpp"
#include "nav_msgs/msg/odometry.hpp"
#include "geometry_msgs/msg/transform_stamped.hpp"
#include "tf2_ros/transform_broadcaster.h"
#include <cmath>

class OdometryPublisher : public rclcpp::Node
{
public:
    OdometryPublisher() : Node("odometry_publisher"), tf_broadcaster_(this)
    {
        odom_publisher_ = this->create_publisher<nav_msgs::msg::Odometry>("odom", 10);
        motor_rps_publisher_ = this->create_publisher<std_msgs::msg::Float32MultiArray>("motor_rps", 10);

        encoder_subscription_ = this->create_subscription<std_msgs::msg::Int32MultiArray>(
            "encoder_ticks", 10, std::bind(&OdometryPublisher::encoder_callback, this, std::placeholders::_1));

        twist_subscription_ = this->create_subscription<geometry_msgs::msg::Twist>(
            "cmd_vel", 10, std::bind(&RobotMotionController::cmd_vel_callback, this, _1));

        tf_timer_ = this->create_wall_timer(
            std::chrono::milliseconds(5), std::bind(&OdometryPublisher::publish_tf, this));

        dt = 0.02;
        wheel_radius = 0.05;
        wheelbase = 0.35;
        counts_per_rev = 420;

    }

private:
    void encoder_callback(const std_msgs::msg::Int32MultiArray::SharedPtr msg)
    {
        int left_ticks_curr = msg->data[0];
        int right_ticks_curr = msg->data[1];

        float left_distance = (left_ticks_curr - left_ticks_prev) * (2 * M_PI * wheel_radius) / counts_per_rev;
        float right_distance = (right_ticks_curr - right_ticks_prev) * (2 * M_PI * wheel_radius) / counts_per_rev;

        float delta_distance = (left_distance + right_distance) / 2;
        float delta_theta = (right_distance - left_distance) / wheelbase;

        x += delta_distance * std::cos(theta);
        y += delta_distance * std::sin(theta);
        theta += delta_theta;

        left_ticks_prev = left_ticks_curr;
        right_ticks_prev = right_ticks_curr;

        odom.header.stamp = this->now();
        odom.pose.pose.position.x = x;
        odom.pose.pose.position.y = y;
        odom.pose.pose.orientation.z = std::sin(theta / 2);
        odom.pose.pose.orientation.w = std::cos(theta / 2);
        odom.twist.twist.linear.x = delta_distance / dt;
        odom.twist.twist.angular.z = delta_theta / dt;

        odom_publisher_->publish(odom);
    }

    void cmd_vel_callback(const geometry_msgs::msg::Twist::SharedPtr msg)
    {
        is_idle_ = false;
        cmd_vel_rxed = true;
        if (msg->linear.x == 0.0 && msg->angular.z == 0.0) {
            cmd_vel_rxed = false;
        }
        
        left_rps = ((2 * msg->linear.x) - (wheelbase * (msg->angular.z))) / (2 * 2 * 3.14 * 0.05);
        right_rps = ((2 * msg->linear.x) + (wheelbase * (msg->angular.z))) / (2 * 2 * 3.14 * 0.05);

        motor_rps_msg.data = {-left_rps, +right_rps};
        motor_rps_publisher_->publish(motor_rps_msg);
    }

    void publish_tf()
    {
        geometry_msgs::msg::TransformStamped transform;
        transform.header.stamp = this->now();
        transform.header.frame_id = "odom";
        transform.child_frame_id = "base_link";
        transform.transform.translation.x = x;
        transform.transform.translation.y = y;
        transform.transform.translation.z = 0.0;
        transform.transform.rotation.z = std::sin(theta / 2);
        transform.transform.rotation.w = std::cos(theta / 2);
        tf_broadcaster_.sendTransform(transform);
    }

    rclcpp::Publisher<nav_msgs::msg::Odometry>::SharedPtr odom_publisher_;
    rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr motor_rps_publisher_;
    rclcpp::Subscription<std_msgs::msg::Int32MultiArray>::SharedPtr encoder_subscription_;
    rclcpp::Subscription<geometry_msgs::msg::Twist>::SharedPtr twist_subscription_;
    tf2_ros::TransformBroadcaster tf_broadcaster_;
    rclcpp::TimerBase::SharedPtr tf_timer_;

    nav_msgs::msg::Odometry odom;

    float dt;
    float wheel_radius;
    float wheelbase;
    int counts_per_rev;

    float x, y, theta;
    int left_ticks_prev, right_ticks_prev;
};

int main(int argc, char **argv)
{
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<OdometryPublisher>());
    rclcpp::shutdown();
    return 0;
}