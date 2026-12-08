package com.sonix.ecommerce.repository;

import com.sonix.ecommerce.model.ProductOrder;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public class OrderRepository {

    private final JdbcTemplate jdbcTemplate;

    public OrderRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<ProductOrder> findOrdersByCustomerEmail(String customerEmail) {
        String sql = "SELECT id, customer_email, product_code, quantity, total_amount, status "
                + "FROM product_orders WHERE customer_email = ?";

        return jdbcTemplate.query(sql, (rs, rowNum) -> {
            ProductOrder order = new ProductOrder();
            order.setId(rs.getLong("id"));
            order.setCustomerEmail(rs.getString("customer_email"));
            order.setProductCode(rs.getString("product_code"));
            order.setQuantity(rs.getInt("quantity"));
            order.setTotalAmount(rs.getDouble("total_amount"));
            order.setStatus(rs.getString("status"));
            return order;
        }, customerEmail);
    }

    public void saveOrder(ProductOrder order) {
        String sql = "INSERT INTO product_orders (customer_email, product_code, quantity, total_amount, status) VALUES (?, ?, ?, ?, ?)";
        jdbcTemplate.update(sql,
                order.getCustomerEmail(),
                order.getProductCode(),
                order.getQuantity(),
                order.getTotalAmount(),
                order.getStatus());
    }
}
