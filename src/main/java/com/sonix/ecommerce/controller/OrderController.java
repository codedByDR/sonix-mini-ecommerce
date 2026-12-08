package com.sonix.ecommerce.controller;

import com.sonix.ecommerce.model.ProductOrder;
import com.sonix.ecommerce.service.OrderService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<ProductOrder> createOrder(@RequestBody Map<String, Object> payload) {
        String email = String.valueOf(payload.get("customerEmail"));
        String productCode = String.valueOf(payload.get("productCode"));
        int quantity = Integer.parseInt(String.valueOf(payload.get("quantity")));
        double unitPrice = Double.parseDouble(String.valueOf(payload.get("unitPrice")));

        ProductOrder created = orderService.placeOrder(email, productCode, quantity, unitPrice);
        return ResponseEntity.ok(created);
    }

    @GetMapping
    public ResponseEntity<List<ProductOrder>> listOrders(@RequestParam String email) {
        return ResponseEntity.ok(orderService.getOrdersForCustomer(email));
    }
}
