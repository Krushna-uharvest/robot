#include "rclcpp/rclcpp.hpp"
#include "nav_msgs/srv/get_map.hpp"
#include "nav_msgs/msg/occupancy_grid.hpp"
#include "sensor_msgs/msg/compressed_image.hpp"
#include "sensor_msgs/msg/laser_scan.hpp"
#include "std_msgs/msg/float32_multi_array.hpp"
#include "std_msgs/msg/empty.hpp"
#include "tf2_ros/transform_listener.h"
#include "tf2_ros/buffer.h"
#include <opencv2/opencv.hpp>
#include <cv_bridge/cv_bridge.hpp>
#include <algorithm>  // for std::max
#include "uharvest_msgs/msg/map_display_meta_data.hpp"  // custom metadata if needed

using namespace std::chrono_literals;

class MapClient : public rclcpp::Node
{
public:
    MapClient()
    : Node("map_client"),
      tf_buffer_(this->get_clock()),
      tf_listener_(tf_buffer_)
    {
        // Service client for retrieving the map
        client_ = this->create_client<nav_msgs::srv::GetMap>("/map_server/map");

        // Publisher for the compressed map image (renamed)
        image_pub_ = this->create_publisher<sensor_msgs::msg::CompressedImage>(
            "/robot/map", 10);

        // Publisher for map metadata
        map_meta_pub_ = this->create_publisher<uharvest_msgs::msg::MapDisplayMetaData>(
            "/robot/map_meta_data", 10);

        // Trigger to fetch map on demand
        get_map_sub_ = this->create_subscription<std_msgs::msg::Empty>(
            "/robot/map/get", 10,
            std::bind(&MapClient::get_map_callback, this, std::placeholders::_1));

        // LIDAR downsampling subscription
        lidar_sub_ = this->create_subscription<sensor_msgs::msg::LaserScan>(
            "/scan", 10,
            std::bind(&MapClient::lidar_callback, this, std::placeholders::_1));
        downsampled_lidar_pub_ = this->create_publisher<std_msgs::msg::Float32MultiArray>(
            "/downsampled_lidar", 10);

        // Prepare OpenCV buffers
        background_ = cv::Mat(480, 848, CV_8UC1, cv::Scalar(0));
        element_    = cv::getStructuringElement(cv::MORPH_RECT, cv::Size(3, 3));
        map_ready_  = false;

        lut_ = cv::Mat(1, 256, CV_8UC1);
        for (int i = 0; i < 256; ++i) {
        int occ = i - 1;
        uint8_t pix = (occ == -1)   ? 127  // unknown → grey
                        : (occ > 50)  ?   0  // occupied→ black
                        :               255; // free    → white
        lut_.at<uint8_t>(i) = pix;
        }
    }

private:
    // --- ROS interfaces ---
    rclcpp::Client<nav_msgs::srv::GetMap>::SharedPtr            client_;
    rclcpp::Publisher<sensor_msgs::msg::CompressedImage>::SharedPtr image_pub_;
    rclcpp::Publisher<uharvest_msgs::msg::MapDisplayMetaData>::SharedPtr map_meta_pub_;
    rclcpp::Subscription<std_msgs::msg::Empty>::SharedPtr      get_map_sub_;

    rclcpp::Subscription<sensor_msgs::msg::LaserScan>::SharedPtr lidar_sub_;
    rclcpp::Publisher<std_msgs::msg::Float32MultiArray>::SharedPtr downsampled_lidar_pub_;

    tf2_ros::Buffer                                          tf_buffer_;
    tf2_ros::TransformListener                               tf_listener_;

    // --- OpenCV members ---
    cv::Mat                                                  raw_map_, converted_map_, background_, element_;
    std::vector<uchar>                                       compressed_data_;

    cv::Mat lut_;

    // --- Map metrics ---
    double                                                   map_ratio_, upscale_ratio_, origin_x_m_, origin_y_m_;
    double                                                   size_x_m_, size_y_m_, resolution_;
    int                                                      upscaled_w_, x_off_px_;
    bool                                                     map_ready_;

    // Process incoming OccupancyGrid into an OpenCV image
    void process_map(const nav_msgs::msg::OccupancyGrid &map)
    {
        raw_map_ = cv::Mat(map.info.height,
                           map.info.width,
                           CV_8SC1,
                           const_cast<int8_t*>(map.data.data()));

        cv::Mat map_u8;
        raw_map_.convertTo(map_u8, CV_8UC1, 1, 1);

        // 3) Apply the LUT
        cv::Mat three_tone;
        cv::LUT(map_u8, lut_, three_tone);

        map_ratio_  = double(map.info.width) / map.info.height;
        upscaled_w_ = std::round(map_ratio_ * 480);

        //cv::threshold(converted_map_, converted_map_, 80, 255, cv::THRESH_BINARY);
        cv::resize(three_tone, converted_map_,
                   cv::Size(upscaled_w_, 480),
                   0, 0, cv::INTER_LINEAR);

        upscale_ratio_ = 480.0 / map.info.height;
        origin_x_m_    = map.info.origin.position.x;
        origin_y_m_    = map.info.origin.position.y;
        size_x_m_      = map.info.width  * map.info.resolution;
        size_y_m_      = map.info.height * map.info.resolution;
        resolution_    = map.info.resolution / upscale_ratio_;
        x_off_px_      = (background_.cols - converted_map_.cols) / 2;
        map_ready_     = true;
    }

    // Publish the JPEG and metadata once the map is ready
    void publish_map_and_meta()
    {
        if (!map_ready_ || converted_map_.empty())
            return;

        x_off_px_ = std::max(x_off_px_, 0);
        
    // --- Ensure converted_map_ fits background dimensions ---
    if (converted_map_.cols > background_.cols || converted_map_.rows > background_.rows) {
        cv::resize(converted_map_, converted_map_, background_.size());
        x_off_px_ = 0;  // no horizontal offset after resize
    }

    cv::Rect roi(x_off_px_, 0,
                     converted_map_.cols,
                     converted_map_.rows);
        converted_map_.copyTo(background_(roi));
        cv::flip(background_, background_, 1);

        cv::imencode(".jpg", background_, compressed_data_);

        sensor_msgs::msg::CompressedImage img_msg;
        img_msg.header.stamp = now();
        img_msg.format       = "jpeg";
        img_msg.data         = compressed_data_;
        image_pub_->publish(img_msg);

        uharvest_msgs::msg::MapDisplayMetaData meta;
        meta.offsets.x   = x_off_px_;
        meta.offsets.y   = 0;
        meta.origin_pose.x     = origin_x_m_;
        meta.origin_pose.y     = origin_y_m_;
        meta.origin_pose.theta = 0.0;
        meta.x_size     = size_x_m_;
        meta.y_size     = size_y_m_;
        meta.resolution = resolution_;
        map_meta_pub_->publish(meta);

        map_ready_ = false;
    }

    // Triggered by /robot/map/get to fetch and publish the map
    void get_map_callback(const std_msgs::msg::Empty::SharedPtr)
    {
        if (!client_->wait_for_service(1s)) {
            RCLCPP_WARN(this->get_logger(),
                        "Service /map_server/map not available");
            return;
        }

        auto req = std::make_shared<nav_msgs::srv::GetMap::Request>();
        client_->async_send_request(
            req,
            [this](rclcpp::Client<nav_msgs::srv::GetMap>::SharedFuture fut) {
                auto res = fut.get();
                process_map(res->map);
                publish_map_and_meta();
            });
    }

    // LIDAR downsampling callback
    void lidar_callback(const sensor_msgs::msg::LaserScan::SharedPtr msg)
    {
        // Downsample to ~90 points
        size_t step = std::max<size_t>(1, msg->ranges.size() / 90);
        std::vector<float> downsampled;
        for (size_t i = 0; i < msg->ranges.size(); i += step) {
            downsampled.push_back(msg->ranges[i]);
        }
        std_msgs::msg::Float32MultiArray arr_msg;
        arr_msg.data = std::move(downsampled);
        downsampled_lidar_pub_->publish(arr_msg);
    }
};

int main(int argc, char **argv)
{
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<MapClient>());
    rclcpp::shutdown();
    return 0;
}