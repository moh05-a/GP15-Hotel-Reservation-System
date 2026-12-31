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
    title: "Rooms & suites",
    screen: Availability,
  },
  {
    id: "reserve",
    title: "Reservation",
    screen: Booking,
  },
  {
    id: "manage",
    title: "Manage booking",
    screen: BookingChanges,
  },
  { id: "rooms", title: "Rooms", screen: Rooms },
  {
    id: "guests",
    title: "Guests",
    screen: Guests,
  },
  {
    id: "front-desk",
    title: "Front desk",
    screen: FrontDesk,
  },
  {
    id: "billing",
    title: "Billing",
    screen: Billing,
  },
  {
    id: "housekeeping",
    title: "Housekeeping",
    screen: Housekeeping,
  },
  {
    id: "dashboard",
    title: "Dashboard",
    screen: Dashboard,
  },
];
