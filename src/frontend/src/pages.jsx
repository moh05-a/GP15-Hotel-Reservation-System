import Dashboard from "./Dashboard";
import Housekeeping from "./Housekeeping";
import Rooms from "./Rooms";
export const pages = [
  {
    id: "rooms",
    title: "Rooms",
    allow: "staff",
    screen: Rooms,
    canBook: false,
  },
  {
    id: "housekeeping",
    title: "Housekeeping",
    allow: "house",
    screen: Housekeeping,
    canBook: false,
  },
  {
    id: "dashboard",
    title: "Dashboard",
    allow: "manager",
    screen: Dashboard,
    canBook: false,
  },
];
