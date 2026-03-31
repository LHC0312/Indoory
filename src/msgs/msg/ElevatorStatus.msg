std_msgs/Header header
string elevator_id
int32 current_floor
bool door_open
bool called
int32 target_floor    # 이동 목표 층 (-1이면 대기 중)
string state          # idle | moving | door_opening | door_closing | waiting
