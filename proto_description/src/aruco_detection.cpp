#include <memory>
#include <vector>
#include <string>
#include <chrono>
#include <cmath>
#include <opencv2/aruco.hpp>
#include <opencv2/core.hpp>
#include <opencv2/opencv.hpp>
#include "rclcpp/rclcpp.hpp"
#include "sensor_msgs/msg/compressed_image.hpp"
#include "aruco_msgs/msg/marker.hpp"
#include "aruco_msgs/msg/marker_array.hpp"
#include <tf2/LinearMath/Matrix3x3.h>
#include <tf2/LinearMath/Quaternion.h>
#include "rclcpp/qos.hpp"

using namespace std::chrono_literals;

class ArucoDetectionNode : public rclcpp::Node
{
public:
    ArucoDetectionNode()
    : Node("aruco_detection_node")
    {
        // Parameters
        this->declare_parameter<double>("marker_size", 0.101); // meters
        this->declare_parameter<std::string>("aruco_dict_type", "DICT_4X4_250");
        this->get_parameter("marker_size", marker_size_);
        std::string dict_type;
        this->get_parameter("aruco_dict_type", dict_type);

        // Select ArUco dictionary
        if (dict_type == "DICT_4X4_50")
            aruco_dict_ = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_4X4_50);
        else if (dict_type == "DICT_4X4_100")
            aruco_dict_ = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_4X4_100);
        else if (dict_type == "DICT_4X4_250")
            aruco_dict_ = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_4X4_250);
        else if (dict_type == "DICT_4X4_1000")
            aruco_dict_ = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_4X4_1000);
        else {
            RCLCPP_WARN(this->get_logger(), "Unknown aruco_dict_type '%s', defaulting to DICT_4X4_50", dict_type.c_str());
            aruco_dict_ = cv::aruco::getPredefinedDictionary(cv::aruco::DICT_4X4_50);
        }

        // Hardcoded camera calibration (edit for your camera)
        camera_matrix_ = (cv::Mat_<double>(3,3) << 
            438.783367, 0.0, 305.593336,
            0.0, 437.302876, 243.738352,
            0.0, 0.0, 1.0);
        dist_coeffs_ = (cv::Mat_<double>(1,5) <<
        -0.361976, 0.110510, 0.001014, 0.000505, 0.000000
    );

        // Subscriptions and publishers
        image_sub_ = this->create_subscription<sensor_msgs::msg::CompressedImage>(
            "/usb_cam_image/compressed",
            rclcpp::SensorDataQoS(),
            std::bind(&ArucoDetectionNode::image_callback, this, std::placeholders::_1));
        marker_pub_ = this->create_publisher<aruco_msgs::msg::MarkerArray>(
            "/aruco_marker_array_topic", 10);
    }

private:
    rclcpp::Subscription<sensor_msgs::msg::CompressedImage>::SharedPtr image_sub_;
    rclcpp::Publisher<aruco_msgs::msg::MarkerArray>::SharedPtr marker_pub_;
    cv::Ptr<cv::aruco::Dictionary> aruco_dict_;
    double marker_size_;
    cv::Mat camera_matrix_;
    cv::Mat dist_coeffs_;

    void image_callback(const sensor_msgs::msg::CompressedImage::SharedPtr msg)
    {
        try {
            cv::Mat image = cv::imdecode(cv::Mat(msg->data), cv::IMREAD_COLOR);
            if (image.empty()) return;

            cv::Mat gray;
            cv::cvtColor(image, gray, cv::COLOR_BGR2GRAY);

            
            cv::GaussianBlur(gray, gray, cv::Size(3, 3), 0);

            cv::Ptr<cv::CLAHE> clahe = cv::createCLAHE(2.0, cv::Size(8, 8));
            clahe->apply(gray, gray);

            std::vector<int> ids;
            std::vector<std::vector<cv::Point2f>> corners;
            std::vector<cv::Vec3d> rvecs, tvecs;

            cv::Ptr<cv::aruco::DetectorParameters> detector_params = cv::aruco::DetectorParameters::create();

            // Increase sensitivity for detection
            detector_params->adaptiveThreshWinSizeMin = 3;    // Smaller window detects finer details
            detector_params->adaptiveThreshWinSizeMax = 30;   // Larger window for robustness
            detector_params->adaptiveThreshWinSizeStep = 10;
            detector_params->adaptiveThreshConstant = 2;      // Lower this if markers are missed

            detector_params->minMarkerPerimeterRate = 0.02;   // Lower to detect small markers
            detector_params->maxMarkerPerimeterRate = 4.0;
            detector_params->polygonalApproxAccuracyRate = 0.03; // Lower = stricter corner detection
            detector_params->cornerRefinementMethod = cv::aruco::CORNER_REFINE_SUBPIX; // More precise corners
            detector_params->cornerRefinementWinSize = 5;
            detector_params->cornerRefinementMaxIterations = 50;
            detector_params->cornerRefinementMinAccuracy = 0.01;

            // Use custom parameters for detection
            cv::aruco::detectMarkers(gray, aruco_dict_, corners, ids, detector_params);



            if (!ids.empty())
                cv::aruco::estimatePoseSingleMarkers(corners, marker_size_, camera_matrix_, dist_coeffs_, rvecs, tvecs);

            aruco_msgs::msg::MarkerArray marker_array_msg;
            for (size_t i = 0; i < ids.size(); ++i) {
                aruco_msgs::msg::Marker marker_msg;
                marker_msg.id = ids[i];
                marker_msg.pose.pose.position.x = tvecs[i][0];
                marker_msg.pose.pose.position.y = tvecs[i][1];
                marker_msg.pose.pose.position.z = tvecs[i][2];
                RCLCPP_INFO(this->get_logger(), "%d , %f , %f , %f", ids[i], marker_msg.pose.pose.position.x, marker_msg.pose.pose.position.y, marker_msg.pose.pose.position.z );

                // Convert rvec to quaternion
                cv::Mat rot_mat;
                cv::Rodrigues(rvecs[i], rot_mat);
                tf2::Matrix3x3 tf_rot(
                    rot_mat.at<double>(0,0), rot_mat.at<double>(0,1), rot_mat.at<double>(0,2),
                    rot_mat.at<double>(1,0), rot_mat.at<double>(1,1), rot_mat.at<double>(1,2),
                    rot_mat.at<double>(2,0), rot_mat.at<double>(2,1), rot_mat.at<double>(2,2)
                );
                tf2::Quaternion q;
                tf_rot.getRotation(q);
                marker_msg.pose.pose.orientation.x = q.x();
                marker_msg.pose.pose.orientation.y = q.y();
                marker_msg.pose.pose.orientation.z = q.z();
                marker_msg.pose.pose.orientation.w = q.w();

                marker_array_msg.markers.push_back(marker_msg);
            }
            marker_pub_->publish(marker_array_msg);

        } catch (const std::exception &e) {
            RCLCPP_ERROR(this->get_logger(), "Image decode or ArUco error: %s", e.what());
        }
    }
};

int main(int argc, char * argv[])
{
    rclcpp::init(argc, argv);
    rclcpp::spin(std::make_shared<ArucoDetectionNode>());
    rclcpp::shutdown();
    return 0;
}