#include <stdio.h>

int main()
{
    int a, b;
    printf("Enter first number : \n");
    scanf("%d", &a);
    printf("Enter second number : \n");
    scanf("%d", &b);
    if (a < b)
    {
        printf(" %d is a big nuber \n", b);
    }
    else
        printf(" %d is a big nuber \n", a);

    return 0;
}