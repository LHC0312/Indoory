std_msgs/Header header
string label
float32 confidence
geometry_msgs/Point position    # world 좌표
int32 floor
int32 track_id
float32[] clip_feature          # 512-dim CLIP embedding
