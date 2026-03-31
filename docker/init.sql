-- delivery_robot DB 초기화

CREATE TABLE IF NOT EXISTS floor_maps (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    floor_number INTEGER NOT NULL,
    map_file_path TEXT NOT NULL,
    is_active   BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMP DEFAULT NOW(),
    updated_at  TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS pois (
    id          SERIAL PRIMARY KEY,
    floor_map_id INTEGER REFERENCES floor_maps(id) ON DELETE CASCADE,
    name        VARCHAR(100) NOT NULL,
    x           FLOAT NOT NULL,
    y           FLOAT NOT NULL,
    yaw         FLOAT DEFAULT 0.0,
    poi_type    VARCHAR(50) NOT NULL   -- delivery | elevator | pickup | entrance | charging
);

CREATE TABLE IF NOT EXISTS delivery_tasks (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    from_floor  INTEGER NOT NULL,
    from_poi_id INTEGER REFERENCES pois(id),
    to_floor    INTEGER NOT NULL,
    to_poi_id   INTEGER REFERENCES pois(id),
    item_description TEXT,
    priority    INTEGER DEFAULT 0,
    status      VARCHAR(50) DEFAULT 'pending',   -- pending | in_progress | done | failed | cancelled
    created_at  TIMESTAMP DEFAULT NOW(),
    updated_at  TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS semantic_objects (
    id          SERIAL PRIMARY KEY,
    label       VARCHAR(100) NOT NULL,
    position_x  FLOAT NOT NULL,
    position_y  FLOAT NOT NULL,
    position_z  FLOAT NOT NULL,
    floor       INTEGER NOT NULL,
    confidence  FLOAT,
    track_id    INTEGER,
    last_seen   TIMESTAMP DEFAULT NOW(),
    created_at  TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS robot_logs (
    id          SERIAL PRIMARY KEY,
    event_type  VARCHAR(50),    -- navigation | grasp | elevator | error
    message     TEXT,
    floor       INTEGER,
    x           FLOAT,
    y           FLOAT,
    created_at  TIMESTAMP DEFAULT NOW()
);

-- 인덱스
CREATE INDEX idx_delivery_tasks_status ON delivery_tasks(status);
CREATE INDEX idx_semantic_objects_floor ON semantic_objects(floor);
CREATE INDEX idx_semantic_objects_label ON semantic_objects(label);
