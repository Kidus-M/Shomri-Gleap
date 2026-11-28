import { createRouter, createWebHistory } from "vue-router";
import { loadUser, useAuth } from "./auth";

declare module "vue-router" {
  interface RouteMeta {
    /** Signed-in users only. */
    auth?: boolean;
    /** Staff only (the Feedback hub). */
    staff?: boolean;
    /** Hide on these pages when already signed in (sign in, sign up). */
    guestOnly?: boolean;
  }
}

export const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    // Public site
    { path: "/", name: "Home", component: () => import("./pages/public/LandingPage.vue") },
    { path: "/signin", name: "Sign in", component: () => import("./pages/public/SignInPage.vue"), meta: { guestOnly: true } },
    { path: "/signup", name: "Create account", component: () => import("./pages/public/SignUpPage.vue"), meta: { guestOnly: true } },

    // The portal, for signed-in people
    {
      path: "/app",
      component: () => import("./components/AdminShell.vue"),
      meta: { auth: true },
      children: [
        { path: "", name: "Dashboard", component: () => import("./pages/DashboardPage.vue") },
        { path: "users", name: "Users", component: () => import("./pages/UsersPage.vue") },
        { path: "orders", name: "Orders", component: () => import("./pages/OrdersPage.vue") },
        { path: "analytics", name: "Analytics", component: () => import("./pages/AnalyticsPage.vue") },
        { path: "settings", name: "Settings", component: () => import("./pages/SettingsPage.vue") },
        { path: "feedback", name: "Feedback overview", component: () => import("./pages/feedback/OverviewPage.vue"), meta: { staff: true } },
        { path: "feedback/bugs", name: "Bugs", component: () => import("./pages/feedback/BugsPage.vue"), meta: { staff: true } },
        { path: "feedback/bugs/:id", name: "Bug report", component: () => import("./pages/feedback/BugPage.vue"), props: true, meta: { staff: true } },
        { path: "feedback/ideas", name: "Ideas", component: () => import("./pages/feedback/IdeasPage.vue"), meta: { staff: true } },
        { path: "feedback/inbox", name: "Support inbox", component: () => import("./pages/feedback/InboxPage.vue"), meta: { staff: true } },
        { path: "feedback/help", name: "Help content", component: () => import("./pages/feedback/HelpPage.vue"), meta: { staff: true } },
      ],
    },
    { path: "/:pathMatch(.*)*", name: "Not found", component: () => import("./pages/NotFoundPage.vue") },
  ],
});

router.beforeEach(async (to) => {
  await loadUser();
  const { user, isStaff } = useAuth();
  if (to.meta.auth && !user.value) return { path: "/signin", query: { next: to.fullPath } };
  if (to.meta.staff && !isStaff.value) return { path: "/app" };
  if (to.meta.guestOnly && user.value) return { path: "/app" };
  return true;
});

router.afterEach((to) => {
  const name = String(to.name ?? "");
  document.title = name && name !== "Home" ? `${name} · Shomri` : "Shomri · Operations for growing distributors";
});
