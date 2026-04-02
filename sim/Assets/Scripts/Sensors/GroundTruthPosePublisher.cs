using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;

namespace BamBotSim.Sensors
{
    public class GroundTruthPosePublisher : MonoBehaviour
    {
        [SerializeField] private string topic = "/sim/ground_truth/pose";
        [SerializeField] private string frameId = "map";
        [SerializeField] private float publishHz = 30f;
        [SerializeField] private Vector3 originOffset = Vector3.zero;

        private ROSConnection _ros;
        private float _interval;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _interval = 1f / publishHz;
            _ros.RegisterPublisher<PoseStampedMsg>(topic);
        }

        private void Update()
        {
            _timer += Time.deltaTime;
            if (_timer < _interval)
            {
                return;
            }

            _timer -= _interval;
            Publish();
        }

        private void Publish()
        {
            var msg = new PoseStampedMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                pose = SensorMessageUtility.BuildPlanarMapPose(transform, originOffset),
            };

            _ros.Publish(topic, msg);
        }
    }
}
