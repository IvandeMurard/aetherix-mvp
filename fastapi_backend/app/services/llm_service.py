import json
import uuid
from typing import Dict, Any, Optional
from anthropic import AsyncAnthropic
from app.config import settings

class LLMService:
    def __init__(self):
        self.client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        self.model = "claude-3-sonnet-20240229"

    async def parse_query(self, text: str) -> Dict[str, Any]:
        """
        Parse natural language query into structured intent using Claude.
        """
        if not settings.ANTHROPIC_API_KEY:
            # Fallback for mock/local dev without key
            return {
                "intent": "Unknown",
                "confidence": 0.0,
                "parameters": {},
                "mock": True
            }

        prompt = f"""
        You are the Aetherix AI Parsing Engine. Your job is to extract intent and parameters from property manager queries about hotel demand and anomalies.
        
        Available Intents:
        1. PredictionRequest: User asking for a demand prediction for a specific date or period.
        2. AnomalyExplanation: User asking why an anomaly (spike/dip) occurred on a specific date.
        3. ActionConfirmation: User confirming or rejecting a recommendation for an anomaly.
        4. Unknown: User saying something unrelated.
        
        Return ONLY a JSON object with:
        - intent: One of the 4 above.
        - confidence: 0.0 to 1.0.
        - parameters: Key-value pairs (e.g., date, property_name, anomaly_type).
        
        User Query: "{text}"
        
        JSON Result:
        """

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=500,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            
            # Extract JSON from response
            content = response.content[0].text
            # Basic JSON extractor in case Claude adds markdown
            start = content.find('{')
            end = content.rfind('}') + 1
            return json.loads(content[start:end])
        except Exception:
            return {
                "intent": "Unknown",
                "confidence": 0.0,
                "parameters": {}
            }

    async def generate_anomaly_receipt(self, anomaly_data: Dict[str, Any]) -> str:
        """
        Generate a natural language narrative (receipt) for an anomaly.
        """
        if not settings.ANTHROPIC_API_KEY:
            return f"Anomaly detected for {anomaly_data.get('date')}. Actual: {anomaly_data.get('actual_value')}, Baseline: {anomaly_data.get('baseline_value')}."

        prompt = f"""
        You are the Aetherix AI Reasoning Engine. Generate a concise, professional, and trust-building "Explainability Receipt" for a hotel property manager regarding a demand anomaly.

        Anomaly Metadata:
        - Date: {anomaly_data.get('date')}
        - Type: {anomaly_data.get('type')} (spike/dip)
        - Actual Guest Count: {anomaly_data.get('actual_value')}
        - Baseline Guest Count: {anomaly_data.get('baseline_value')}
        - Revenue Impact: ${anomaly_data.get('estimated_roi_impact'):.2f}
        - Weather: {anomaly_data.get('weather_summary', 'N/A')}
        - Nearby Events: {anomaly_data.get('events_summary', 'None identified')}

        Requirements:
        1. Keep it under 3 sentences.
        2. Mention the financial impact specifically.
        3. Correlate the data points (e.g., "The weather and local concert explain the spike").
        4. Use a supportive, operational tone.

        Narrative Receipt:
        """

        try:
            response = await self.client.messages.create(
                model=self.model,
                max_tokens=300,
                messages=[
                    {"role": "user", "content": prompt}
                ]
            )
            return response.content[0].text.strip()
        except Exception:
            return f"I've detected a {anomaly_data.get('type')} on {anomaly_data.get('date')}. This represents a ${anomaly_data.get('estimated_roi_impact'):.2f} revenue impact against your normal baseline."
