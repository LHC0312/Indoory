using System.Collections;
using UnityEngine;
using Unity.Robotics.ROSTCPConnector;
using RosMessageTypes.Std;
using BamBotSim.Runtime;

namespace BamBotSim.Elevator
{
    public class ElevatorController : MonoBehaviour
    {
        [Header("Topics")]
        [SerializeField] private string doorCmdTopic = "/sim/elevator/door_cmd";
        [SerializeField] private string callFloorTopic = "/elevator/call_floor";
        [SerializeField] private string statusTopic = "/elevator/status";
        [SerializeField] private bool publishStatus;

        [Header("Floor Positions (Unity Y)")]
        [SerializeField] private float[] floorYPositions = { 0f, 3.7f, 6.9f };

        [Header("Movement")]
        [SerializeField] private float travelTimePerFloor = 5.0f;
        [SerializeField] private float closeWaitSeconds = 2.0f;
        [SerializeField] private Transform cabinTransform;
        [SerializeField] private Animator doorAnimator;

        public enum ElevatorState
        {
            Idle,
            Moving,
            DoorOpen,
        }

        private ElevatorState _state = ElevatorState.Idle;
        private int _currentFloor;
        private ROSConnection _ros;
        private Coroutine _moveRoutine;

        private void Start()
        {
            _ros = ROSConnection.GetOrCreateInstance();
            _ros.Subscribe<BoolMsg>(doorCmdTopic, OnDoorCmd);
            _ros.Subscribe<Int32Msg>(callFloorTopic, OnCallFloor);

            if (publishStatus)
            {
                _ros.RegisterPublisher<StringMsg>(statusTopic);
            }

            if (cabinTransform == null)
            {
                cabinTransform = transform;
            }

            if (floorYPositions.Length > 0)
            {
                Vector3 pos = cabinTransform.localPosition;
                cabinTransform.localPosition = new Vector3(pos.x, floorYPositions[0], pos.z);
            }
        }

        private void OnDoorCmd(BoolMsg msg)
        {
            UnityMainThreadDispatcher.Instance.Enqueue(() =>
            {
                if (msg.data)
                {
                    OpenDoor();
                }
                else
                {
                    CloseDoor();
                }
            });
        }

        private void OnCallFloor(Int32Msg msg)
        {
            if (floorYPositions.Length == 0)
            {
                return;
            }

            int targetFloorIdx = Mathf.Clamp(msg.data - 1, 0, floorYPositions.Length - 1);
            UnityMainThreadDispatcher.Instance.Enqueue(() =>
            {
                if (_state == ElevatorState.Moving)
                {
                    return;
                }

                if (_moveRoutine != null)
                {
                    StopCoroutine(_moveRoutine);
                }

                _moveRoutine = StartCoroutine(MoveToFloor(targetFloorIdx));
            });
        }

        private IEnumerator MoveToFloor(int targetFloorIdx)
        {
            if (_state == ElevatorState.Moving || targetFloorIdx == _currentFloor)
            {
                _moveRoutine = null;
                yield break;
            }

            CloseDoor();
            yield return new WaitForSeconds(closeWaitSeconds);

            _state = ElevatorState.Moving;
            PublishStatus("moving");

            int floorDiff = Mathf.Abs(targetFloorIdx - _currentFloor);
            float travelTime = Mathf.Max(0.01f, floorDiff * travelTimePerFloor);
            float targetY = floorYPositions[targetFloorIdx];
            float startY = cabinTransform.localPosition.y;
            float elapsed = 0f;

            while (elapsed < travelTime)
            {
                elapsed += Time.deltaTime;
                float t = Mathf.SmoothStep(0f, 1f, elapsed / travelTime);
                cabinTransform.localPosition = new Vector3(
                    cabinTransform.localPosition.x,
                    Mathf.Lerp(startY, targetY, t),
                    cabinTransform.localPosition.z
                );
                yield return null;
            }

            cabinTransform.localPosition = new Vector3(
                cabinTransform.localPosition.x,
                targetY,
                cabinTransform.localPosition.z
            );

            _currentFloor = targetFloorIdx;
            _state = ElevatorState.Idle;
            PublishStatus($"arrived_{targetFloorIdx + 1}");

            yield return new WaitForSeconds(0.5f);
            OpenDoor();
            _moveRoutine = null;
        }

        public void OpenDoor()
        {
            if (_state == ElevatorState.Moving)
            {
                return;
            }

            if (doorAnimator != null)
            {
                doorAnimator.SetTrigger("Open");
            }

            _state = ElevatorState.DoorOpen;
            PublishStatus("door_open");
        }

        public void CloseDoor()
        {
            if (doorAnimator != null)
            {
                doorAnimator.SetTrigger("Close");
            }

            _state = ElevatorState.Idle;
            PublishStatus("door_closed");
        }

        private void PublishStatus(string status)
        {
            if (!publishStatus)
            {
                return;
            }

            _ros.Publish(
                statusTopic,
                new StringMsg($"{{\"floor\":{_currentFloor + 1},\"status\":\"{status}\"}}")
            );
        }
    }
}
