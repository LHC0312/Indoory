using UnityEngine;

namespace BamBotSim.Building
{
    /// <summary>
    /// Converts between the building.yaml 2D map convention and Unity world space.
    /// building.yaml (x, y) maps to Unity (x, floorHeight, z).
    /// </summary>
    public static class BuildingCoordinateUtility
    {
        public static Vector3 MapToUnity(float mapX, float mapY, float floorHeight = 0f)
        {
            return new Vector3(mapX, floorHeight, mapY);
        }

        public static Vector2 UnityToMap(Vector3 unityPosition)
        {
            return new Vector2(unityPosition.x, unityPosition.z);
        }

        public static Vector3 YawToUnityDirection(float yawRadians)
        {
            return new Vector3(Mathf.Cos(yawRadians), 0f, Mathf.Sin(yawRadians));
        }
    }
}
