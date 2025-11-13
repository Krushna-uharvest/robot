import { users, navigationLogs, waypoints, type User, type InsertUser, type NavigationLog, type InsertNavigationLog, type Waypoint, type InsertWaypoint } from "@shared/schema";

export interface IStorage {
  getUser(id: number): Promise<User | undefined>;
  getUserByUsername(username: string): Promise<User | undefined>;
  createUser(user: InsertUser): Promise<User>;
  
  // Navigation logs
  createNavigationLog(log: InsertNavigationLog): Promise<NavigationLog>;
  updateNavigationLog(id: number, updates: Partial<NavigationLog>): Promise<NavigationLog | undefined>;
  getNavigationLogs(limit?: number): Promise<NavigationLog[]>;
  
  // Waypoints
  createWaypoint(waypoint: InsertWaypoint): Promise<Waypoint>;
  updateWaypoint(name: string, waypoint: Partial<InsertWaypoint>): Promise<Waypoint | undefined>;
  getWaypoints(): Promise<Waypoint[]>;
  getWaypointByName(name: string): Promise<Waypoint | undefined>;
}

export class MemStorage implements IStorage {
  private users: Map<number, User>;
  private navigationLogs: Map<number, NavigationLog>;
  private waypoints: Map<string, Waypoint>;
  private currentUserId: number;
  private currentLogId: number;
  private currentWaypointId: number;

  constructor() {
    this.users = new Map();
    this.navigationLogs = new Map();
    this.waypoints = new Map();
    this.currentUserId = 1;
    this.currentLogId = 1;
    this.currentWaypointId = 1;
  }

  async getUser(id: number): Promise<User | undefined> {
    return this.users.get(id);
  }

  async getUserByUsername(username: string): Promise<User | undefined> {
    return Array.from(this.users.values()).find(
      (user) => user.username === username,
    );
  }

  async createUser(insertUser: InsertUser): Promise<User> {
    const id = this.currentUserId++;
    const user: User = { ...insertUser, id };
    this.users.set(id, user);
    return user;
  }

  async createNavigationLog(log: InsertNavigationLog): Promise<NavigationLog> {
    const id = this.currentLogId++;
    const navigationLog: NavigationLog = {
      id,
      targetPoint: log.targetPoint,
      status: log.status,
      startTime: new Date(),
      endTime: log.endTime || null,
      distance: log.distance || null,
      duration: log.duration || null,
    };
    this.navigationLogs.set(id, navigationLog);
    return navigationLog;
  }

  async updateNavigationLog(id: number, updates: Partial<NavigationLog>): Promise<NavigationLog | undefined> {
    const existingLog = this.navigationLogs.get(id);
    if (!existingLog) return undefined;

    const updatedLog = { ...existingLog, ...updates };
    this.navigationLogs.set(id, updatedLog);
    return updatedLog;
  }

  async getNavigationLogs(limit = 50): Promise<NavigationLog[]> {
    const logs = Array.from(this.navigationLogs.values());
    return logs.slice(-limit).reverse();
  }

  async createWaypoint(waypoint: InsertWaypoint): Promise<Waypoint> {
    const id = this.currentWaypointId++;
    const newWaypoint: Waypoint = {
      ...waypoint,
      id,
      lastUpdated: new Date(),
    };
    this.waypoints.set(waypoint.name, newWaypoint);
    return newWaypoint;
  }

  async updateWaypoint(name: string, waypoint: Partial<InsertWaypoint>): Promise<Waypoint | undefined> {
    const existing = this.waypoints.get(name);
    if (!existing) return undefined;

    const updated: Waypoint = {
      ...existing,
      ...waypoint,
      lastUpdated: new Date(),
    };
    this.waypoints.set(name, updated);
    return updated;
  }

  async getWaypoints(): Promise<Waypoint[]> {
    return Array.from(this.waypoints.values());
  }

  async getWaypointByName(name: string): Promise<Waypoint | undefined> {
    return this.waypoints.get(name);
  }
}

export const storage = new MemStorage();
