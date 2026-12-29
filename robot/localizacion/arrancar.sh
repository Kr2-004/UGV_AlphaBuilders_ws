source /opt/ros/humble/setup.bash; source /home/ws/ugv_ws/install/setup.bash
ros2 run nav2_map_server map_server --ros-args --params-file /tmp/loc/amcl.yaml > /tmp/loc/map_server.log 2>&1 &
ros2 run nav2_amcl amcl --ros-args --params-file /tmp/loc/amcl.yaml > /tmp/loc/amcl.log 2>&1 &
ros2 run nav2_lifecycle_manager lifecycle_manager --ros-args -p autostart:=true -p node_names:="[map_server, amcl]" > /tmp/loc/lifecycle.log 2>&1 &
wait
