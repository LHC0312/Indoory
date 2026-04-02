using System.Collections.Generic;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Geometry;

namespace BamBotSim.Sensors
{
    public class PackagePosesPublisher : MonoBehaviour
    {
        [SerializeField] private string topic = "/sim/package_poses";
        [SerializeField] private string frameId = "map";
        [SerializeField] private float publishHz = 10f;
        [SerializeField] private Vector3 originOffset = Vector3.zero;

        private ROSConnection _ros;
        private float _interval;
        private float _timer;
        private uint _seqId;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _interval = 1f / publishHz;
            _ros.RegisterPublisher<PoseArrayMsg>(topic);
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
            GameObject[] packages = GameObject.FindGameObjectsWithTag("Package");
            var poses = new List<PoseMsg>(packages.Length);

            foreach (GameObject pkg in packages)
            {
                poses.Add(SensorMessageUtility.BuildPlanarMapPose(pkg.transform, originOffset));
            }

            var msg = new PoseArrayMsg
            {
                header = SensorMessageUtility.BuildHeader(ref _seqId, frameId),
                poses = poses.ToArray(),
            };

            _ros.Publish(topic, msg);
        }
    }
}
