import pytest
from fastapi import status
from sqlalchemy import select, insert
from app.db.models import Property


class TestProperties:
    @pytest.mark.asyncio(loop_scope="function")
    async def test_create_property(self, test_client, db_session, authenticated_user):
        """Test creating an property."""
        property_data = {"name": "Test Property", "description": "Test Description"}
        create_response = await test_client.post(
            "/properties/", json=property_data, headers=authenticated_user["headers"]
        )

        assert create_response.status_code == status.HTTP_200_OK
        created_property = create_response.json()
        assert created_property["name"] == property_data["name"]
        assert created_property["description"] == property_data["description"]

        # Check if the property is in the database
        property = await db_session.execute(
            select(Property).where(Property.id == created_property["id"])
        )
        property = property.scalar()

        assert property is not None
        assert property.name == property_data["name"]
        assert property.description == property_data["description"]

    @pytest.mark.asyncio(loop_scope="function")
    async def test_read_properties(self, test_client, db_session, authenticated_user):
        """Test reading properties."""
        # Create multiple properties
        properties_data = [
            {
                "name": "First Property",
                "description": "First Description",
                "user_id": authenticated_user["user"].id,
            },
            {
                "name": "Second Property",
                "description": "Second Description",
                "user_id": authenticated_user["user"].id,
            },
        ]
        # create properties in the database
        for property_data in properties_data:
            await db_session.execute(insert(Property).values(**property_data))

        await db_session.commit()  # Add commit to ensure properties are saved

        # Read properties - test pagination response
        read_response = await test_client.get(
            "/properties/", headers=authenticated_user["headers"]
        )
        assert read_response.status_code == status.HTTP_200_OK
        response_data = read_response.json()

        # Check pagination structure
        assert "properties" in response_data
        assert "total" in response_data
        assert "page" in response_data
        assert "size" in response_data

        properties = response_data["properties"]

        # Filter properties created in this test (to avoid interference from other tests)
        test_properties = [
            property for property in properties if property["name"] in ["First Property", "Second Property"]
        ]

        assert len(test_properties) == 2
        assert any(property["name"] == "First Property" for property in test_properties)
        assert any(property["name"] == "Second Property" for property in test_properties)

    @pytest.mark.asyncio(loop_scope="function")
    async def test_delete_property(self, test_client, db_session, authenticated_user):
        """Test deleting an property."""
        # Create an property directly in the database
        property_data = {
            "name": "Property to Delete",
            "description": "Will be deleted",
            "user_id": authenticated_user["user"].id,
        }
        await db_session.execute(insert(Property).values(**property_data))

        # Get the created property from database
        db_property = (
            await db_session.execute(select(Property).where(Property.name == property_data["name"]))
        ).scalar()

        # Delete the property
        delete_response = await test_client.delete(
            f"/properties/{db_property.id}", headers=authenticated_user["headers"]
        )
        assert delete_response.status_code == status.HTTP_200_OK

        # Verify property is deleted from database
        db_check = (
            await db_session.execute(select(Property).where(Property.id == db_property.id))
        ).scalar()
        assert db_check is None

    @pytest.mark.asyncio(loop_scope="function")
    async def test_delete_nonexistent_property(self, test_client, authenticated_user):
        """Test deleting an property that doesn't exist."""
        # Try to delete non-existent property
        delete_response = await test_client.delete(
            "/properties/00000000-0000-0000-0000-000000000000",
            headers=authenticated_user["headers"],
        )
        assert delete_response.status_code == status.HTTP_404_NOT_FOUND

    @pytest.mark.asyncio(loop_scope="function")
    async def test_unauthorized_read_properties(self, test_client):
        """Test reading properties without authentication."""
        response = await test_client.get("/properties/")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.asyncio(loop_scope="function")
    async def test_unauthorized_create_property(self, test_client):
        """Test creating property without authentication."""
        property_data = {"name": "Unauthorized Property", "description": "Should fail"}
        response = await test_client.post("/properties/", json=property_data)
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.asyncio(loop_scope="function")
    async def test_unauthorized_delete_property(self, test_client):
        """Test deleting property without authentication."""
        response = await test_client.delete(
            "/properties/00000000-0000-0000-0000-000000000000"
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
