#!/bin/bash
# Cámara pan-tilt a 5 MP en ROS 2 (correr dentro del contenedor)
ros2 run usb_cam usb_cam_node_exe --ros-args --params-file /home/ws/ugv_ws/src/ugv_main/ugv_vision/config/params.yaml -p image_width:=2592 -p image_height:=1944 -p framerate:=15.0
