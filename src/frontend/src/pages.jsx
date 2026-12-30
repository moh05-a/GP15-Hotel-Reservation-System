import Rooms from "./Rooms";
import Availability from "./Availability";
import Guests from "./Guests";
export const pages = [
  {
    id: "search",
    title: "Find a room",
    allow: "public",
    screen: Availability,
    canBook: false,
  },
  {
    id: "rooms",
    title: "Rooms",
    allow: "staff",
    screen: Rooms,
    canBook: false,
  },
  {
    id: "guests",
    title: "Guests",
    allow: "desk",
    screen: Guests,
    canBook: false,
  },
];
