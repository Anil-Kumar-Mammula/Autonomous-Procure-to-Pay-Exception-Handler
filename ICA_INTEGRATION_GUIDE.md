# IBM Consulting Advantage (ICA) Integration Guide

## Overview
This guide explains how to use the `application.jsonld` file to integrate your Invoice Exception Handler with IBM Consulting Advantage (ICA).

## What is the JSON-LD File?

The `application.jsonld` file is a **machine-readable description** of your application that ICA can consume to:
- Understand your system architecture
- Discover available APIs and agents
- Learn about data models and workflows
- Integrate intelligently with your application

## How ICA Uses JSON-LD

### 1. **System Discovery**
ICA reads the JSON-LD to understand:
- What agents exist in your system
- What capabilities each agent has
- What data flows between components
- What APIs are available

### 2. **Semantic Understanding**
Using Schema.org vocabulary, ICA can:
- Interpret the meaning of your data structures
- Understand relationships between entities
- Map your concepts to standard ontologies

### 3. **Intelligent Integration**
ICA can use this metadata to:
- Automatically generate integration code
- Suggest optimal integration points
- Validate data compatibility
- Provide intelligent recommendations

## Integration Methods

### Method 1: Direct API Integration

ICA can read your JSON-LD and call your REST APIs:

```python
# ICA reads application.jsonld
ica_client.load_application_metadata("application.jsonld")

# ICA discovers your upload endpoint
upload_endpoint = ica_client.discover_endpoint("Upload Invoice")
# Returns: POST http://localhost:8000/api/invoices/upload

# ICA can now interact with your system
response = ica_client.call_endpoint(upload_endpoint, data=invoice_data)
```

### Method 2: Agent-to-Agent Communication

ICA can communicate with your agents using the metadata:

```python
# ICA discovers your agents
parser_agent = ica_client.discover_agent("agent:parser")
# Returns: Document Parser Agent with capabilities

# ICA sends data to your agent
result = ica_client.send_to_agent(
    agent=parser_agent,
    input_type="PDF document",
    data=pdf_bytes
)
```

### Method 3: Workflow Integration

ICA can integrate into your workflow:

```python
# ICA reads your workflow
workflow = ica_client.load_workflow("Invoice Processing Workflow")

# ICA can inject itself at specific steps
ica_client.inject_at_step(
    workflow=workflow,
    step="Classify",  # After classification
    action=ica_analysis_function
)
```

## Practical Usage Examples

### Example 1: ICA as Analysis Agent

Add ICA between Classification and Resolution:

```python
# In orchestrator.py, after classification:
if ica_enabled:
    ica_result = ica_client.analyze_exception(
        invoice_data=invoice_data,
        classification=classification_result,
        match_result=match_result
    )
    
    # ICA provides enhanced recommendations
    classification_result["ica_recommendation"] = ica_result
```

### Example 2: ICA for Complex Decisions

Use ICA for high-severity exceptions:

```python
# In resolution_agent.py:
if classification_result["severity"] == "high":
    # Consult ICA for complex cases
    ica_decision = ica_client.get_recommendation(
        context=application_jsonld,
        invoice=invoice_data,
        exception=classification_result
    )
    
    # Use ICA's recommendation
    return execute_ica_recommendation(ica_decision)
```

### Example 3: ICA Learning from History

ICA can learn from your audit logs:

```python
# ICA reads historical data
audit_trail = get_audit_trail()
ica_client.train_on_history(
    audit_data=audit_trail,
    application_context=application_jsonld
)

# ICA provides improved recommendations
recommendation = ica_client.predict_best_action(invoice_data)
```

## Serving JSON-LD to ICA

### Option 1: Static File Serving

Add to your FastAPI app (main.py):

```python
from fastapi.responses import FileResponse

@app.get("/application.jsonld")
async def get_application_metadata():
    """Serve application metadata for ICA discovery"""
    return FileResponse(
        "application.jsonld",
        media_type="application/ld+json"
    )
```

ICA can then discover your app:
```
GET http://localhost:8000/application.jsonld
```

### Option 2: Dynamic Metadata Endpoint

Create a dynamic endpoint that generates JSON-LD:

```python
@app.get("/api/metadata")
async def get_metadata():
    """Dynamic application metadata"""
    with open("application.jsonld", "r") as f:
        metadata = json.load(f)
    
    # Add runtime information
    metadata["p2p:runtime"] = {
        "status": "running",
        "uptime": get_uptime(),
        "active_agents": get_active_agents()
    }
    
    return metadata
```

### Option 3: ICA Discovery Protocol

Implement ICA's discovery protocol:

```python
@app.get("/.well-known/ica-metadata")
async def ica_discovery():
    """ICA discovery endpoint"""
    return {
        "@context": "https://ibm.com/consulting/advantage/",
        "application": "http://localhost:8000/application.jsonld",
        "version": "1.0.0",
        "capabilities": ["invoice-processing", "exception-handling"],
        "status": "available"
    }
```

## ICA Integration Patterns

### Pattern 1: ICA as Advisor

ICA provides recommendations but doesn't make decisions:

```
Your Agent → ICA (consult) → Your Agent (decide)
```

### Pattern 2: ICA as Decision Maker

ICA makes decisions for specific scenarios:

```
Your Agent → ICA (decide) → Execute ICA Decision
```

### Pattern 3: ICA as Validator

ICA validates decisions made by your agents:

```
Your Agent (decide) → ICA (validate) → Execute if Valid
```

### Pattern 4: ICA as Learning System

ICA learns from your system and improves over time:

```
Your System → Audit Logs → ICA (learn) → Improved Recommendations
```

## Configuration

Create `ica_config.json`:

```json
{
  "ica_enabled": true,
  "ica_endpoint": "https://ica.ibm.com/api/v1",
  "ica_api_key": "your-api-key",
  "integration_mode": "advisor",
  "use_cases": [
    "complex_exception_analysis",
    "high_severity_decisions",
    "vendor_risk_assessment"
  ],
  "metadata_url": "http://localhost:8000/application.jsonld"
}
```

## Next Steps

1. **Contact IBM**: Get ICA API credentials and documentation
2. **Choose Integration Pattern**: Decide how ICA fits in your workflow
3. **Implement ICA Client**: Use the provided utility (see ica_client.py)
4. **Test Integration**: Start with advisor mode
5. **Monitor Performance**: Track ICA recommendations vs outcomes
6. **Iterate**: Refine integration based on results

## Benefits of JSON-LD Integration

✅ **Automatic Discovery**: ICA finds your APIs without manual configuration
✅ **Semantic Understanding**: ICA understands your domain concepts
✅ **Version Compatibility**: JSON-LD handles schema evolution
✅ **Interoperability**: Standard format works with multiple systems
✅ **Documentation**: Self-documenting integration
✅ **Flexibility**: Easy to extend and modify

## Support

For ICA-specific questions:
- IBM Consulting Advantage Documentation
- IBM Support Portal
- Your IBM Account Manager

For application-specific questions:
- See README.md
- Check application.jsonld for system details
- Review agent documentation in agents/ directory