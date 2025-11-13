#include "rclcpp/rclcpp.hpp"
#include "std_msgs/msg/int8.hpp"
#include <array>

enum class State : int8_t {
    INIT = 0,
    MAPPING = 1,
    DEPLOY_POINTS = 2,
    SERVING = 3,
    WAIT = 4,
    DOCK = 5,
    CHARGE = 6,
    UNDOCK = 7
};

class HotelRobotFSM : public rclcpp::Node
{
public:
    HotelRobotFSM()
        : Node("hotel_robot_fsm"), current_state(State::INIT)
    {
        state_pub_ = this->create_publisher<std_msgs::msg::Int8>("robot_state", 10);
        command_sub_ = this->create_subscription<std_msgs::msg::Int8>(
            "command_state", 10,
            std::bind(&HotelRobotFSM::command_callback, this, std::placeholders::_1));

        timer_ = this->create_wall_timer(
            std::chrono::seconds(1),
            std::bind(&HotelRobotFSM::publish_state, this));

        publish_state();
        RCLCPP_INFO(this->get_logger(), "Hotel Robot FSM started. Listening on /command_state (int8).");
    }

private:
    void publish_state()
    {
        auto msg = std_msgs::msg::Int8();
        msg.data = static_cast<int8_t>(current_state);
        state_pub_->publish(msg);
        RCLCPP_DEBUG(this->get_logger(), "Published state: %d", msg.data);
    }

    void command_callback(const std_msgs::msg::Int8::SharedPtr msg)
    {
        int8_t command = msg->data;
        RCLCPP_INFO(this->get_logger(), "Received command: %d", command);

        if (command < 0 || command > 7) {
            RCLCPP_WARN(this->get_logger(), "Invalid state number: %d", command);
            return;
        }

        State target_state = static_cast<State>(command);

        if (!is_transition_valid(current_state, target_state)) {
            RCLCPP_WARN(this->get_logger(), "Invalid transition: %d -> %d",
                        static_cast<int>(current_state), command);
            return;
        }

        current_state = target_state;
        publish_state();
    }

    bool is_transition_valid(State from, State to) const
    {
        return transition_matrix[static_cast<int>(from)][static_cast<int>(to)];
    }

    State current_state;
    rclcpp::Publisher<std_msgs::msg::Int8>::SharedPtr state_pub_;
    rclcpp::Subscription<std_msgs::msg::Int8>::SharedPtr command_sub_;
    rclcpp::TimerBase::SharedPtr timer_;

    const bool transition_matrix[8][8] = {
        // INIT, MAP, DEPLOY, SERVE, WAIT, DOCK, CHARGE, UNDOCK
        {1, 1, 1, 1, 1, 0, 0, 0}, // INIT
        {1, 1, 1, 1, 1, 1, 0, 0}, // MAPPING
        {1, 1, 1, 1, 1, 1, 0, 0}, // DEPLOY_POINTS
        {1, 1, 1, 1, 1, 1, 0, 0}, // SERVING
        {1, 1, 1, 1, 1, 1, 0, 0}, // WAIT
        {1, 1, 1, 1, 1, 1, 1, 1}, // DOCK
        {1, 1, 1, 0, 1, 1, 1, 1}, // CHARGE
        {1, 1, 1, 1, 1, 1, 0, 1}  // UNDOCK
    };
};

int main(int argc, char **argv)
{
    rclcpp::init(argc, argv);
    auto node = std::make_shared<HotelRobotFSM>();
    rclcpp::spin(node);
    rclcpp::shutdown();
    return 0;
}
