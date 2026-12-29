import { ApiCheckPage } from "./ApiCheckPage";
import { MenuPage } from "./MenuPage";
import { TaskPage } from "./TaskPage";

export function App() {
  const [, page, name] = window.location.pathname.split("/");
  if (page === "tasks" && name) return <TaskPage id={name} />;
  if (page === "subjects" && name) return <MenuPage subject={name} />;
  if (page === "api-check") return <ApiCheckPage />;
  return <MenuPage />;
}
