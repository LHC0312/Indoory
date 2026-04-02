using UnityEngine;

namespace BamBotSim.Building
{
    public class POIMarker : MonoBehaviour
    {
        public enum POIType
        {
            Entrance,
            Elevator,
            Pickup,
            Delivery,
            Charging,
        }

        [Header("POI Info")]
        public string poiName = "";
        public POIType poiType = POIType.Entrance;
        public float yaw;

        private void OnDrawGizmos()
        {
            Gizmos.color = poiType switch
            {
                POIType.Elevator => Color.yellow,
                POIType.Pickup => Color.cyan,
                POIType.Delivery => Color.green,
                POIType.Charging => Color.blue,
                _ => Color.white,
            };

            Gizmos.DrawSphere(transform.position, 0.15f);
            Gizmos.DrawRay(
                transform.position,
                BuildingCoordinateUtility.YawToUnityDirection(yaw) * 0.5f
            );

#if UNITY_EDITOR
            UnityEditor.Handles.Label(transform.position + Vector3.up * 0.3f, poiName);
#endif
        }
    }
}
