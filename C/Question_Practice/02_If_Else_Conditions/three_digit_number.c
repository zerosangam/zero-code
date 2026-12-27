#include <stdio.h>

int main()
{
    int n;
    printf("Enter number : \n");
    scanf("%d", &n);
    if (n >= 100 && n <= 999)

    {
        printf("Yes %d is a three digit number \n", n);
    }
    else
        printf("%d is not a three digit number \n", n);

    return 0;
}