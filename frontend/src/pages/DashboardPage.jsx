import { Link } from "react-router-dom";

export default function DashboardPage() {
    return (
        <div style={{ padding: "2rem" }}>
            <h1>Dashboard</h1>

            <p>Welcome to SwarmDev Dashboard</p>

            <div style={{ marginTop: "20px" }}>
                <Link to="/project">
                    <button>Create Project</button>
                </Link>
            </div>
        </div>
    );
}