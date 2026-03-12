"use client";

import { useEffect, useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import Link from "next/link";
import { destroySession } from "../(auth)/actions";
import { 
  readProperties, 
  getPropertyBaselines, 
  getPmsConnection,
  getPropertyAnomalies,
  triggerAnomalyDetection
} from "@/app/openapi-client";
import { Skeleton } from "@/components/ui/skeleton";
import { Badge } from "@/components/ui/badge";
import { AlertTriangle, TrendingUp, TrendingDown, RefreshCcw } from "lucide-react";

interface BaselineMetrics {
  avg_daily_guests: number;
  weekday_avg: number;
  weekend_avg: number;
  total_reservations_analyzed: number;
  days_analyzed: number;
}

interface Anomaly {
  id: string;
  type: "Spike" | "Dip";
  date: string;
  baselineValue: number;
  actualValue: number;
  severity: "Low" | "Medium" | "High";
  status: "Active" | "Acknowledged" | "Dismissed";
  recommendation: string;
}

// Dashboard page implementation
// Story 2.4: Calculate Baseline Captation Rates
// ARCHITECTURE RULE: This component must be strictly presentational or handle high-level state.
export default function DashboardPage() {
  const [loading, setLoading] = useState(true);
  const [isConnected, setIsConnected] = useState(false);
  const [baselines, setBaselines] = useState<BaselineMetrics | null>(null);
  const [anomalies, setAnomalies] = useState<Anomaly[]>([]);
  const [propertyName, setPropertyName] = useState<string | null>(null);
  const [propertyId, setPropertyId] = useState<string | null>(null);
  const [isDetecting, setIsDetecting] = useState(false);

  useEffect(() => {
    async function fetchData() {
      try {
        const pmsRes = await getPmsConnection();
        if (pmsRes.data?.isConnected) {
          setIsConnected(true);
          
          const propsRes = await readProperties();
          if (propsRes.data && propsRes.data.items && propsRes.data.items.length > 0) {
            const firstProp = propsRes.data.items[0];
            setPropertyName(firstProp.name);
            setPropertyId(firstProp.id);
            
            const [baseRes, anomalyRes] = await Promise.all([
              getPropertyBaselines({ path: { property_id: firstProp.id } }),
              getPropertyAnomalies({ path: { property_id: firstProp.id } })
            ]);

            if (baseRes.data) {
              setBaselines(baseRes.data as BaselineMetrics);
            }
            if (anomalyRes.data) {
              setAnomalies(anomalyRes.data as Anomaly[]);
            }
          }
        }
      } catch (err) {
        console.error("Failed to fetch dashboard data:", err);
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, []);

  const handleManualDetection = async () => {
    if (!propertyId) return;
    setIsDetecting(true);
    try {
      const res = await triggerAnomalyDetection({ path: { property_id: propertyId } });
      if (res.data) {
        setAnomalies(res.data as Anomaly[]);
      }
    } catch (err) {
      console.error("Detection failed:", err);
    } finally {
      setIsDetecting(false);
    }
  };

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950 p-8">
      <div className="max-w-6xl mx-auto space-y-8">
        <div className="flex justify-between items-center">
          <div>
            <h1 className="text-3xl font-bold tracking-tight">Aetherix Dashboard</h1>
            <p className="text-muted-foreground">
              {propertyName ? `Monitoring ${propertyName}` : "Welcome back to your workspace."}
            </p>
          </div>
          <form action={destroySession}>
            <Button variant="outline" type="submit">Sign Out</Button>
          </form>
        </div>

        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                Baseline Daily Guests
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                <div className="text-2xl font-bold">{baselines?.avg_daily_guests || 0}</div>
              )}
              <p className="text-xs text-muted-foreground">
                Average across last {baselines?.days_analyzed || 0} days
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                Weekday Baseline
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                <div className="text-2xl font-bold">{baselines?.weekday_avg || 0}</div>
              )}
              <p className="text-xs text-muted-foreground">
                Mon-Thu & Sun night occupancy
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                Weekend Baseline
              </CardTitle>
            </CardHeader>
            <CardContent>
              {loading ? (
                <Skeleton className="h-8 w-16" />
              ) : (
                <div className="text-2xl font-bold text-amber-500">{baselines?.weekend_avg || 0}</div>
              )}
              <p className="text-xs text-muted-foreground">
                Fri-Sat high volume nights
              </p>
            </CardContent>
          </Card>

          <Card>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">
                Data Freshness
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-green-500">Live</div>
              <p className="text-xs text-muted-foreground">
                Syncing via Webhooks
              </p>
            </CardContent>
          </Card>
        </div>

        {isConnected && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold tracking-tight">Demand Anomalies</h2>
              <Button 
                variant="ghost" 
                size="sm" 
                onClick={handleManualDetection} 
                disabled={isDetecting}
                className="text-zinc-500 hover:text-zinc-950"
              >
                <RefreshCcw className={`w-4 h-4 mr-2 ${isDetecting ? 'animate-spin' : ''}`} />
                {isDetecting ? "Analyzing..." : "Refresh Insights"}
              </Button>
            </div>
            
            <div className="grid gap-4 md:grid-cols-1 lg:grid-cols-2">
              {anomalies.length > 0 ? (
                anomalies.map((anomaly) => (
                  <Card key={anomaly.id} className="border-l-4 border-l-amber-500">
                    <CardHeader className="pb-2">
                      <div className="flex justify-between items-start">
                        <div className="flex items-center gap-2">
                          {anomaly.type === "Spike" ? (
                            <TrendingUp className="w-5 h-5 text-amber-500" />
                          ) : (
                            <TrendingDown className="w-5 h-5 text-zinc-500" />
                          )}
                          <CardTitle className="text-lg">
                            {anomaly.type} Detected: {new Date(anomaly.date).toLocaleDateString([], { month: 'short', day: 'numeric', weekday: 'short' })}
                          </CardTitle>
                        </div>
                        <Badge variant={anomaly.severity === "High" ? "destructive" : "secondary"}>
                          {anomaly.severity} Priority
                        </Badge>
                      </div>
                      <CardDescription>
                        Predicted Volume: {anomaly.actualValue} guests (vs {anomaly.baselineValue} baseline)
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="flex items-start gap-4 p-3 bg-zinc-100 dark:bg-zinc-900 rounded-lg">
                        <AlertTriangle className="w-5 h-5 text-amber-600 mt-1 shrink-0" />
                        <div>
                          <p className="font-semibold text-sm">Staffing Recommendation</p>
                          <p className="text-sm text-muted-foreground">{anomaly.recommendation}</p>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))
              ) : (
                <Card className="lg:col-span-2 border-dashed flex flex-col items-center justify-center p-12 text-center">
                  <div className="w-12 h-12 rounded-full bg-green-100 dark:bg-green-900 flex items-center justify-center mb-4">
                    <RefreshCcw className="w-6 h-6 text-green-600" />
                  </div>
                  <CardTitle className="mb-2">No Anomalies Detected</CardTitle>
                  <CardDescription>
                    Everything looks normal for the next 7 days. Your upcoming volume aligns with historical baselines.
                  </CardDescription>
                </Card>
              )}
            </div>
          </div>
        )}

        {!isConnected && (
          <Card className="mt-8 border-dashed">
            <CardHeader>
              <CardTitle>Semantic Anomaly Engine</CardTitle>
              <CardDescription>
                Awaiting data ingestion. Connect your PMS to begin monitoring baseline captation rates.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link href="/settings/integrations">
                <Button>Connect PMS Integration</Button>
              </Link>
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
