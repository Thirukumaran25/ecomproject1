from rest_framework import viewsets, permissions, filters, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from django.db.models import Prefetch
from rest_framework.views import APIView
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated

from .models import Category, Product, Order, OrderItem
from .serializers import CategorySerializer, ProductSerializer, OrderSerializer, OrderItemSerializer

class IsAuthenticatedOrReadOnly(permissions.IsAuthenticatedOrReadOnly):
    pass

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]

class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related("category").all()
    serializer_class = ProductSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["category", "is_active"]
    search_fields = ["name", "description", "category__name"]
    ordering_fields = ["created_at", "price", "name"]

class OrderViewSet(viewsets.ModelViewSet):
    serializer_class = OrderSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [filters.OrderingFilter]
    ordering_fields = ["created_at", "updated_at"]

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .select_related("user")
            .prefetch_related(Prefetch("items", queryset=OrderItem.objects.select_related("product")))
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=True, methods=["get"], url_path="items")
    def items(self, request, pk=None):
        order = self.get_object()
        items = order.items.select_related("product").all()
        return Response(OrderItemSerializer(items, many=True).data)

class RegistrationView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        username = request.data.get("username", "").strip()
        email = request.data.get("email", "").strip()
        password = request.data.get("password", "")

        if not username or not password:
            return Response({"detail": "Username and password required"}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(username=username).exists():
            return Response({"detail": "Username already exists"}, status=status.HTTP_400_BAD_REQUEST)
        try:
            validate_password(password)
        except ValidationError as e:
            return Response({"detail": list(e.messages)}, status=status.HTTP_400_BAD_REQUEST)

        user = User.objects.create_user(username=username, email=email, password=password)
        return Response({"id": user.id, "username": user.username, "email": user.email}, status=status.HTTP_201_CREATED)



class CartView(APIView):
    permission_classes = [IsAuthenticated]

    def get_order(self, user):
        return Order.objects.prefetch_related("items__product").filter(user=user, status="pending").first()

    def get(self, request):
        order = self.get_order(request.user)
        if not order:
            return Response({"items": [], "total_amount": 0})
        return Response(OrderSerializer(order).data)

    def post(self, request):
        product_id = request.data.get('product_id')
        quantity_str = request.data.get('quantity', '1')

        try:
            quantity = int(quantity_str)
            if quantity <= 0:
                return Response({'error': 'Quantity must be positive'}, status=status.HTTP_400_BAD_REQUEST)
        except (ValueError, TypeError):
            return Response({'error': 'Invalid quantity'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            product = Product.objects.get(id=product_id)
        except Product.DoesNotExist:
            return Response({'error': 'Product not found'}, status=status.HTTP_404_NOT_FOUND)

        order, _ = Order.objects.get_or_create(user=request.user, status='pending')

        item, created = OrderItem.objects.get_or_create(
            order=order, product=product,
            defaults={'unit_price': product.price, 'quantity': quantity}
        )
        if not created:
            item.quantity += quantity
            item.save()

        return Response({'message': 'Product added to cart'}, status=status.HTTP_200_OK)

    def patch(self, request):
        """ Update quantity """
        item_id = request.data.get("item_id")
        quantity = request.data.get("quantity")

        try:
            quantity = int(quantity)
            if quantity < 1:
                return Response({"error": "Quantity must be at least 1"}, status=400)
        except:
            return Response({"error": "Invalid quantity"}, status=400)

        try:
            item = OrderItem.objects.get(id=item_id, order__user=request.user, order__status="pending")
            item.quantity = quantity
            item.save()
            return Response({"message": "Quantity updated"})
        except OrderItem.DoesNotExist:
            return Response({"error": "Item not found"}, status=404)

    def delete(self, request):
        """ Remove item """
        item_id = request.data.get("item_id")
        try:
            item = OrderItem.objects.get(id=item_id, order__user=request.user, order__status="pending")
            item.delete()
            return Response({"message": "Item removed from cart"})
        except OrderItem.DoesNotExist:
            return Response({"error": "Item not found"}, status=404)

    def put(self, request):
        """ Checkout """
        order = self.get_order(request.user)
        if not order or order.items.count() == 0:
            return Response({"error": "Cart is empty"}, status=400)
        order.status = "completed"
        order.save()
        return Response({"message": "Order completed"})