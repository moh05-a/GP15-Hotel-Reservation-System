import Dashboard from "./Dashboard";
import Housekeeping from "./Housekeeping";
import Rooms from "./Rooms";
import Availability from "./Availability";
import Guests from "./Guests";
import Booking from "./Booking";
import BookingChanges from "./BookingChanges";
import FrontDesk from "./FrontDesk";
import Billing from "./Billing";
export const pages = [
  {
    id: "search",
    title: "Find a room",
    allow: "public",
    screen: Availability,
    canBook: true,
  },
  {
    id: "reserve",
    title: "Your hold",
    allow: "public",
    screen: Booking,
    canBook: true,
  },
  {
    id: "manage",
    title: "Manage booking",
    allow: "public",
    screen: BookingChanges,
    canBook: true,
  },
  { id: "rooms", title: "Rooms", allow: "staff", screen: Rooms, canBook: true },
  {
    id: "guests",
    title: "Guests",
    allow: "desk",
    screen: Guests,
    canBook: true,
  },
  {
    id: "front-desk",
    title: "Front desk",
    allow: "desk",
    screen: FrontDesk,
    canBook: true,
  },
  {
    id: "billing",
    title: "Billing",
    allow: "desk",
    screen: Billing,
    canBook: true,
  },
  {
    id: "housekeeping",
    title: "Housekeeping",
    allow: "house",
    screen: Housekeeping,
    canBook: true,
  },
  {
    id: "dashboard",
    title: "Dashboard",
    allow: "manager",
    screen: Dashboard,
    canBook: true,
  },
];
