#include <stdio.h>

int main()
{
    int a;
    int b;
    printf("Enter your furst number : \n");
    scanf("%d", &a);
    printf("Enter your second number : \n");
    scanf("%d", &b);
    int d = a % b;
    printf("The remendir is : %d\n", d);
    printf("The dividing total number is : %d \n", a / b);
    return 0;
}