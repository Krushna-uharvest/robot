import { pgTable, text, serial, integer, boolean, decimal, timestamp } from "drizzle-orm/pg-core";
import { createInsertSchema } from "drizzle-zod";
import { z } from "zod";

export const users = pgTable("users", {
  id: serial("id").primaryKey(),
  username: text("username").notNull().unique(),
  password: text("password").notNull(),
});

// Robot navigation logs for tracking
export const navigationLogs = pgTable("navigation_logs", {
  id: serial("id").primaryKey(),
  targetPoint: text("target_point").notNull(),
  startTime: timestamp("start_time").defaultNow().notNull(),
  endTime: timestamp("end_time"),
  status: text("status").notNull(), // 'started', 'completed', 'failed'
  distance: decimal("distance", { precision: 10, scale: 2 }),
  duration: integer("duration"), // in seconds
});

// Robot waypoints cache
export const waypoints = pgTable("waypoints", {
  id: serial("id").primaryKey(),
  name: text("name").notNull().unique(),
  type: text("type").notNull(), // 'delivery', 'production', 'charging', 'recycling'
  positionX: decimal("position_x", { precision: 10, scale: 2 }).notNull(),
  positionY: decimal("position_y", { precision: 10, scale: 2 }).notNull(),
  theta: decimal("theta", { precision: 10, scale: 2 }).notNull(),
  lastUpdated: timestamp("last_updated").defaultNow().notNull(),
});

export const insertUserSchema = createInsertSchema(users).pick({
  username: true,
  password: true,
});

export const insertNavigationLogSchema = createInsertSchema(navigationLogs).omit({
  id: true,
  startTime: true,
});

export const insertWaypointSchema = createInsertSchema(waypoints).omit({
  id: true,
  lastUpdated: true,
});

export type InsertUser = z.infer<typeof insertUserSchema>;
export type User = typeof users.$inferSelect;
export type InsertNavigationLog = z.infer<typeof insertNavigationLogSchema>;
export type NavigationLog = typeof navigationLogs.$inferSelect;
export type InsertWaypoint = z.infer<typeof insertWaypointSchema>;
export type Waypoint = typeof waypoints.$inferSelect;
